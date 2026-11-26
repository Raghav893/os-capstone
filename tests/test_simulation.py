import unittest
from pathlib import Path

from oslab import deadlock, memory, scheduling, storage
from oslab.scheduling import Process
from oslab.workload import load


DATA = Path(__file__).resolve().parents[1] / "data"
SAMPLE = load(DATA / "campus.json")


class SchedulingTests(unittest.TestCase):
    def test_sample_metrics(self):
        expected = {"FCFS": (5.6, 9.2, 5.6), "SJF": (4.4, 8, 4.4), "RR": (4, 7.6, 1.6)}
        for policy, metrics in expected.items():
            with self.subTest(policy=policy):
                result = scheduling.simulate(SAMPLE.processes, SAMPLE.quantum, policy)
                summary = result["summary"]
                self.assertEqual((summary["avg_wait"], summary["avg_turnaround"], summary["avg_response"]), metrics)
                self.assertAlmostEqual(summary["utilization_pct"], 100 * 18 / 19)
                self.assertIn({"start": 15, "end": 16, "process": None}, result["timeline"])

    def test_round_robin_arrival_at_slice_boundary(self):
        result = scheduling.simulate((Process("A", 0, 4), Process("B", 2, 1)), 2, "RR")
        self.assertEqual([row["process"] for row in result["timeline"]], ["A", "B", "A"])
        self.assertEqual([row["completion"] for row in result["process_metrics"]], [5, 3])

    def test_single_job_and_initial_idle(self):
        result = scheduling.simulate((Process("A", 3, 1),), 1, "FCFS")
        self.assertEqual(result["timeline"], [{"start": 0, "end": 3, "process": None},
                                             {"start": 3, "end": 4, "process": "A"}])
        self.assertEqual(result["summary"]["avg_wait"], 0)
        self.assertEqual(result["summary"]["utilization_pct"], 25)

    def test_sjf_tie_preserves_queue_order(self):
        jobs = (Process("Z", 0, 2), Process("Y", 0, 2), Process("A", 0, 1))
        result = scheduling.simulate(jobs, 1, "SJF")
        self.assertEqual([row["process"] for row in result["timeline"]], ["A", "Z", "Y"])


class MemoryTests(unittest.TestCase):
    def test_sample_faults_and_frame_capacity_experiment(self):
        second = load(DATA / "campus_4_frames.json")
        self.assertEqual(second.references, SAMPLE.references)
        for workload, expected in ((SAMPLE, [9, 10, 7]), (second, [10, 8, 6])):
            for policy, faults in zip(memory.POLICIES, expected):
                with self.subTest(frames=workload.frames, policy=policy):
                    run = memory.simulate(workload.references, workload.frames, policy)
                    self.assertEqual(run["summary"]["faults"], faults)
                    self.assertEqual(run["summary"]["hits"] + faults, len(workload.references))
                    self.assertTrue(all(len(row["frames"]) <= workload.frames for row in run["trace"]))

    def test_hits_change_lru_but_keep_fifo_load_order(self):
        references = (1, 2, 1, 3)
        self.assertEqual(memory.simulate(references, 2, "LRU")["trace"][-1]["evicted"], 2)
        self.assertEqual(memory.simulate(references, 2, "FIFO")["trace"][-1]["evicted"], 1)

    def test_one_frame_repeated_page_and_page_zero(self):
        rows = memory.simulate((0, 0, 1), 1, "OPT")["trace"]
        self.assertEqual([row["hit"] for row in rows], [False, True, False])
        self.assertEqual(rows[-1]["evicted"], 0)


class DeadlockTests(unittest.TestCase):
    def test_safe_snapshot_has_replayable_sequence(self):
        run = deadlock.analyze(SAMPLE.snapshots[0])
        self.assertTrue(run["summary"]["banker_safe"])
        self.assertEqual(run["safety"]["sequence"], ["P2", "P3", "P1"])
        self.assertEqual(run["safety"]["final_work"], [3, 2])

    def test_unsafe_snapshot_can_make_progress_with_current_requests(self):
        run = deadlock.analyze(SAMPLE.snapshots[1])
        self.assertFalse(run["summary"]["banker_safe"])
        self.assertEqual(run["detection"]["sequence"], ["P1", "P2"])
        self.assertEqual(run["summary"]["deadlocked_count"], 0)

    def test_detection_reports_holders_and_excludes_zero_allocation(self):
        run = deadlock.analyze(SAMPLE.snapshots[2])
        self.assertEqual(run["detection"]["unresolved"], ["P1", "P2"])
        self.assertEqual(run["detection"]["excluded"], ["P3"])


class StorageTests(unittest.TestCase):
    def test_sample_distances(self):
        for policy, total in zip(storage.POLICIES, (718, 190, 238)):
            with self.subTest(policy=policy):
                run = storage.simulate(SAMPLE.disk_requests, SAMPLE.head, SAMPLE.direction, policy)
                self.assertEqual(run["summary"]["movement"], total)
                self.assertEqual(run["trace"][-1]["total"], total)
                self.assertCountEqual([row["to"] for row in run["trace"]], SAMPLE.disk_requests)

    def test_sstf_equal_distance_preserves_request_order(self):
        rows = storage.simulate((7, 3), 5, "up", "SSTF")["trace"]
        self.assertEqual([row["to"] for row in rows], [7, 3])

    def test_look_down_services_duplicates_and_current_head(self):
        run = storage.simulate((6, 5, 0, 5, 9), 5, "down", "LOOK")
        self.assertEqual([row["to"] for row in run["trace"]], [5, 5, 0, 6, 9])
        self.assertEqual(run["summary"]["movement"], 14)

    def test_single_request_at_head_has_zero_movement(self):
        for policy in storage.POLICIES:
            self.assertEqual(storage.simulate((0,), 0, "down", policy)["summary"]["movement"], 0)
