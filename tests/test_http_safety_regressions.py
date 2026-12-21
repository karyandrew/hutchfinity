"""HTTP handler security, idle-exit, timeout, and cup rollback regressions."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

TESTS_DIR = Path(__file__).resolve().parent
ROOT = TESTS_DIR.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TESTS_DIR))

import hutchfinity as generator  # noqa: E402
import print_settings  # noqa: E402
from test_generator_safety import TemporaryOutput, tetrahedron  # noqa: E402


class HttpAndSafetyRegressions(TemporaryOutput):
    def _start_server(self):
        from http.server import ThreadingHTTPServer
        import threading
        server = generator._make_server(self.out, 0) if hasattr(generator, "_make_server") else ThreadingHTTPServer(("127.0.0.1", 0), generator.App)
        generator.App.out_dir = self.out
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(timeout=2)))
        return port

    def test_http_rejects_untrusted_host_header(self):
        from http.client import HTTPConnection
        port = self._start_server()
        for host, expected in ((f"127.0.0.1:{port}", 200), (f"localhost:{port}", 200),
                               (f"evil.example:{port}", 403), ("evil.example", 403)):
            with self.subTest(host=host):
                conn = HTTPConnection("127.0.0.1", port, timeout=2)
                conn.request("GET", "/health", headers={"Host": host})
                resp = conn.getresponse()
                resp.read()
                conn.close()
                self.assertEqual(resp.status, expected)

    def test_http_requires_header_and_handles_deep_json_and_500(self):
        from http.client import HTTPConnection
        port = self._start_server()
        # Missing X-Hutchfinity header -> 403
        conn = HTTPConnection("127.0.0.1", port, timeout=2)
        conn.request("POST", "/build", body=b"{}", headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
        resp = conn.getresponse()
        resp.read()
        conn.close()
        self.assertEqual(resp.status, 403)
        # Deeply nested JSON (triggers RecursionError in json.loads) -> 400 JSON instead of connection reset
        deep = b"[" * 5000 + b"]" * 5000
        conn = HTTPConnection("127.0.0.1", port, timeout=2)
        conn.request("POST", "/build", body=deep,
                     headers={"Host": f"127.0.0.1:{port}", "X-Hutchfinity": "1", "Content-Type": "application/json"})
        resp = conn.getresponse()
        body = json.loads(resp.read())
        conn.close()
        self.assertEqual(resp.status, 400)
        self.assertIn("error", body)
        # Unexpected exception inside run_build -> 500 JSON instead of connection reset
        with patch.object(generator, "build_module", side_effect=RuntimeError("unexpected boom")):
            conn = HTTPConnection("127.0.0.1", port, timeout=2)
            conn.request("POST", "/build", body=json.dumps({"x": 2, "y": 2, "h": 5}).encode(),
                         headers={"Host": f"127.0.0.1:{port}", "X-Hutchfinity": "1", "Content-Type": "application/json"})
            resp = conn.getresponse()
            body = json.loads(resp.read())
            conn.close()
            self.assertEqual(resp.status, 500)
            self.assertIn("error", body)

    def test_idle_exit_does_not_terminate_active_post_request(self):
        import socket
        import threading
        import time
        from http.client import HTTPConnection
        started = threading.Event()
        release = threading.Event()
        real_server_cls = generator.ThreadingHTTPServer
        created = []

        class FastTimeoutServer(real_server_cls):
            def handle_request(self):
                self.timeout = 0.05
                return super().handle_request()

        def make_server(*args, **kwargs):
            srv = FastTimeoutServer(*args, **kwargs)
            created.append(srv)
            return srv

        def slow_build(*args, **kwargs):
            started.set()
            release.wait(timeout=3)
            return {"path": str(self.out), "files": [], "notes": [], "summary": "ok"}

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]

        done = threading.Event()
        with patch.object(generator, "build_module", side_effect=slow_build), \
                patch.object(generator, "ThreadingHTTPServer", side_effect=make_server), \
                patch.object(generator, "IDLE_EXIT_SECONDS", 0.05):
            generator.App.active_builds = 0
            generator.App.active_requests = 0
            server_thread = threading.Thread(
                target=lambda: (generator.serve(self.out, port, False, True), done.set()),
                daemon=True,
            )
            server_thread.start()
            for _ in range(50):
                if created:
                    break
                time.sleep(0.01)
            self.assertTrue(created, "server did not start")
            # Age last_used past IDLE_EXIT_SECONDS right before sending POST.
            with generator.App.activity_lock:
                generator.App.last_used = time.time() - 10
            conn = HTTPConnection("127.0.0.1", port, timeout=3)
            conn.request("POST", "/build", body=json.dumps({"x": 2, "y": 2, "h": 5}).encode(),
                         headers={"Host": f"127.0.0.1:{port}", "X-Hutchfinity": "1", "Content-Type": "application/json"})
            self.assertTrue(started.wait(timeout=2), "POST did not reach build_module")
            time.sleep(0.15)  # longer than IDLE_EXIT_SECONDS + handle_request timeout
            self.assertFalse(done.is_set(), "serve() exited while POST build was still active")
            release.set()
            resp = conn.getresponse()
            self.assertEqual(resp.status, 200)
            resp.read()
            conn.close()
            # Now let idle_exit terminate serve() cleanly within ~0.15s.
            server_thread.join(timeout=3)
            self.assertFalse(server_thread.is_alive(), "serve() did not exit after becoming idle")

    def test_run_openscad_timeout_raises_build_error(self):
        with patch.object(generator, "find_openscad", return_value=["openscad"]), \
                patch.object(generator.subprocess, "run",
                             side_effect=generator.subprocess.TimeoutExpired(["openscad"], 1)):
            with self.assertRaisesRegex(generator.BuildError, "timed out"):
                generator.run_openscad("tub", generator.ENTRY, [])

    def test_install_shortcut_escapes_apostrophes_and_wraps_errors(self):
        captured = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = cmd
            return generator.subprocess.CompletedProcess(cmd, 0)

        with patch.object(generator.platform, "system", return_value="Darwin"), \
                patch.object(generator, "ROOT", Path("/tmp/O'Connor/hutchfinity")), \
                patch.object(generator.subprocess, "run", side_effect=fake_run):
            generator.install_shortcut(self.out)
        script = captured["cmd"][captured["cmd"].index("-e") + 1]
        # Inside AppleScript double-quoted string, single backslash before ' is invalid; backslash must be doubled.
        self.assertIn("\\\\'", script)
        with patch.object(generator.platform, "system", return_value="Darwin"), \
                patch.object(generator.subprocess, "run",
                             side_effect=generator.subprocess.CalledProcessError(1, ["osacompile"])):
            with self.assertRaisesRegex(generator.BuildError, "shortcut"):
                generator.install_shortcut(self.out)

    def test_webbed_core_rejects_oversized_process_road(self):
        oversized = print_settings.print_options({"type": "process", "name": "huge", "outer_wall_line_width": "6"})
        with self.assertRaisesRegex(generator.BuildError, "webbed"):
            generator.build_module(2, 2, 5, "integral-grid", self.out, {"casing_core": "webbed"}, oversized)
        # Solid core does not use core_road and should remain unaffected.
        with patch.object(generator, "render", return_value=tetrahedron()):
            generator.build_module(2, 2, 5, "integral-grid", self.out, {"casing_core": "solid"}, oversized)

    def test_separate_grid_manifest_records_grid_size_and_facets(self):
        with patch.object(generator, "render", return_value=tetrahedron()):
            result = generator.build_module(2, 2, 5, "separate-grid", self.out)
        manifest = json.loads((Path(result["path"]) / "manifest.json").read_text())
        self.assertIn("grid", manifest["sizes_mm"])
        self.assertIn("grid", manifest["facets"])

    def test_publish_cup_files_rollback_preserves_existing_cups(self):
        cups = self.out / "cups"
        cups.mkdir()
        (cups / "existing.3mf").write_bytes(b"keep-me")
        (cups / "cup-1.3mf").write_bytes(b"old-cup")
        (cups / "cup-1.PRINTING.md").mkdir()  # conflict: directory occupies output filename
        staging = self.out / "work" / "result"
        staging.mkdir(parents=True)
        (staging / "cup-1.3mf").write_bytes(b"new-cup")
        (staging / "cup-1.PRINTING.md").write_text("guide")
        with self.assertRaisesRegex(generator.BuildError, "folder occupies"):
            generator.publish_cup_files(staging, cups)
        self.assertEqual((cups / "existing.3mf").read_bytes(), b"keep-me")
        self.assertEqual((cups / "cup-1.3mf").read_bytes(), b"old-cup")

    def test_app_start_skips_self_update_unless_opted_in(self):
        cases = (
            ([], False),
            (["--auto-update"], True),
            (["--auto-update", "--no-update"], False),
        )
        for flags, expect_update in cases:
            with self.subTest(flags=flags), \
                    patch.object(generator.sys, "argv", ["hutchfinity.py", "--no-browser", *flags]), \
                    patch.object(generator, "self_update") as update, \
                    patch.object(generator, "serve", return_value=0) as serve:
                self.assertEqual(generator.main(), 0)
            self.assertEqual(update.call_count, 1 if expect_update else 0)
            serve.assert_called_once()


if __name__ == "__main__":
    unittest.main()
