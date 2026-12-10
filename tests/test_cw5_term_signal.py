#!/usr/bin/python3
"""Row cw5-term-signal: the live region's signal handlers never write inside its own write.

`LiveRegion` writes each frame through a buffered stream, and its handlers for SIGINT and
SIGTERM, for ^Z and for the continue wrote to that stream too. A signal that landed while a
frame's write was in flight made the handler write re-entrantly: `RuntimeError: reentrant call
inside <_io.BufferedWriter>`, and the caller exited 1. Now nothing is written inside the write:
the cursor a SIGINT or SIGTERM leaves owed is shown by `close`; a ^Z waits for the write to
return, shows the cursor, then stops; a continue leaves the hide owed, and the next draw pays it.
Outside a write each handler does what it did before.

Each held write is a real `BufferedWriter` over a stand-in raw stream that raises the signal
inside its own `write`, so the handler runs while the buffer's lock is held. ^Z and the continue
are sent to a recording handler set before the region installs its own, so no test stops this
process. Run as `python3 tests/test_cw5_term_signal.py [Class]`. Stdlib, 3.9.
"""
import io
import os
import signal
import subprocess
import sys
import textwrap
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
LIB = os.path.join(os.path.dirname(HERE), "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)
from agentik_term import term  # noqa: E402

PY = "/usr/bin/python3" if os.access("/usr/bin/python3", os.X_OK) else sys.executable
SIGTSTP = getattr(signal, "SIGTSTP", None)
SIGCONT = getattr(signal, "SIGCONT", None)


class _Held(io.RawIOBase):
    """A raw stream whose next write, while armed, raises `sig` (one, or a tuple in turn) inside
    itself; with `fd`, each write also goes to that descriptor, so a child's parent reads what
    reached the terminal."""

    def __init__(self, sig, fd=None):
        io.RawIOBase.__init__(self)
        self.sig, self.armed, self.data, self.fd = sig, True, bytearray(), fd

    def writable(self):
        return True

    def write(self, b):
        if self.armed:
            self.armed = False
            for sig in self.sig if isinstance(self.sig, tuple) else (self.sig,):
                signal.raise_signal(sig)
        self.data += bytes(b)
        if self.fd is not None:
            os.write(self.fd, bytes(b))
        return len(b)

    def text(self):
        return bytes(self.data).decode("utf-8")


def _last_cursor(text):
    """The last cursor escape in `text`: "show", "hide" or None."""
    show, hide = text.rfind(term.SHOW_CURSOR), text.rfind(term.HIDE_CURSOR)
    if show < 0 and hide < 0:
        return None
    return "show" if show > hide else "hide"


class _ClearHook(term.LiveRegion):
    """A region that, once armed, gets a ^Z just as its write clears its in-flight mark."""

    hook = False

    def __setattr__(self, name, value):
        object.__setattr__(self, name, value)
        if name == "_writing" and value is False and self.hook:
            object.__setattr__(self, "hook", False)
            signal.raise_signal(SIGTSTP)


def _region(sig, fd=None, cls=term.LiveRegion):
    raw = _Held(sig, fd)
    text = io.TextIOWrapper(io.BufferedWriter(raw), encoding="utf-8")
    stream = term._Stream(text, False)
    mode = term.Mode(surface=term.SURFACE_SCREEN, redraw=True)
    return raw, cls(stream=stream, mode=mode, cursor=True, install_signals=True)


class _Signals(unittest.TestCase):
    """Every handler the region touches is put back; ^Z and the continue go to recorders."""

    def setUp(self):
        sigs = [signal.SIGINT, signal.SIGTERM] + [s for s in (SIGTSTP, SIGCONT) if s is not None]
        for sig in sigs:
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        signal.signal(signal.SIGINT, signal.default_int_handler)
        self.stops, self.conts = [], []
        self.raw = None
        if SIGTSTP is not None:
            signal.signal(SIGTSTP, lambda signum, _frame: self.stops.append(self.raw.text()))
        if SIGCONT is not None:
            signal.signal(SIGCONT, lambda signum, _frame: self.conts.append(self.raw.text()))

    def region(self, sig, armed=True, cls=term.LiveRegion):
        self.raw, region = _region(sig, cls=cls)
        self.raw.armed = armed
        return self.raw, region


class HeldWriteTest(_Signals):
    def test_a_sigint_in_the_draws_write_ends_by_keyboardinterrupt_and_close_shows(self):
        raw, region = self.region(signal.SIGINT)
        with self.assertRaises(KeyboardInterrupt):
            region.draw(["row one", "row two"])
        region.close()
        out = raw.text()
        self.assertIn("row two", out)
        self.assertTrue(out.endswith(term.SHOW_CURSOR), repr(out[-20:]))
        self.assertLess(out.index(term.HIDE_CURSOR), out.rindex(term.SHOW_CURSOR))
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_a_sigterm_in_the_draws_write_goes_to_the_previous_handler_and_close_shows(self):
        got = []
        signal.signal(signal.SIGTERM, lambda signum, _frame: got.append(signum))
        raw, region = self.region(signal.SIGTERM)
        region.draw(["row one"])
        self.assertEqual(got, [signal.SIGTERM])
        self.assertTrue(raw.text().endswith(term.SYNC_END), repr(raw.text()[-20:]))
        region.close()
        self.assertTrue(raw.text().endswith(term.SHOW_CURSOR))

    @unittest.skipIf(SIGTSTP is None, "no SIGTSTP here")
    def test_a_sigtstp_in_the_draws_write_stops_after_the_write_with_the_cursor_shown(self):
        raw, region = self.region(SIGTSTP)
        region.draw(["row one"])
        self.assertEqual(len(self.stops), 1)
        seen = self.stops[0]
        self.assertIn("row one", seen)
        self.assertTrue(seen.endswith(term.SYNC_END + term.SHOW_CURSOR), repr(seen[-20:]))
        self.assertNotEqual(signal.getsignal(SIGTSTP), region._on_sigtstp)
        n = len(raw.data)
        region.close()
        self.assertEqual(len(raw.data), n)

    @unittest.skipIf(SIGTSTP is None or SIGCONT is None, "no SIGTSTP or SIGCONT here")
    def test_a_sigcont_in_the_shows_write_leaves_the_hide_to_the_next_draw(self):
        raw, region = self.region(SIGCONT, armed=False)
        region.draw(["row one"])
        raw.armed = True
        signal.raise_signal(SIGTSTP)
        self.assertEqual(len(self.conts), 1)
        self.assertEqual(len(self.stops), 1)
        self.assertTrue(self.stops[0].endswith(term.SHOW_CURSOR), repr(self.stops[0][-20:]))
        self.assertTrue(raw.text().endswith(term.SHOW_CURSOR))
        region.draw(["row two"])
        out = raw.text()
        self.assertIn(term.HIDE_CURSOR, out[out.rindex(term.SHOW_CURSOR):])
        region.close()
        self.assertTrue(raw.text().endswith(term.SHOW_CURSOR))

    @unittest.skipIf(SIGCONT is None, "no SIGCONT here")
    def test_a_sigcont_in_closes_write_leaves_the_cursor_shown(self):
        raw, region = self.region(SIGCONT, armed=False)
        region.draw(["row one"])
        raw.armed = True
        region.close()
        self.assertEqual(len(self.conts), 1)
        self.assertTrue(raw.text().endswith(term.SHOW_CURSOR), repr(raw.text()[-20:]))

    @unittest.skipIf(SIGTSTP is None, "no SIGTSTP here")
    def test_a_sigtstp_and_a_sigint_in_one_write_go_to_the_callers_stop_handler(self):
        mine = signal.getsignal(SIGTSTP)
        default_stops, real = [], signal.raise_signal

        def guard(sig):     # a default stop would stop this test process: it is counted instead
            if sig == SIGTSTP and signal.getsignal(SIGTSTP) == signal.SIG_DFL:
                default_stops.append(sig)
                return
            real(sig)

        raw, region = self.region((SIGTSTP, signal.SIGINT))
        with mock.patch.object(signal, "raise_signal", guard):
            with self.assertRaises(KeyboardInterrupt):
                region.draw(["row one"])
        self.assertEqual((len(self.stops), default_stops), (1, []))
        self.assertIs(signal.getsignal(SIGTSTP), mine)
        self.assertTrue(self.stops[0].endswith(term.SHOW_CURSOR), repr(self.stops[0][-20:]))

    @unittest.skipIf(SIGTSTP is None, "no SIGTSTP here")
    def test_a_second_sigtstp_as_the_write_ends_joins_the_owed_stop(self):
        raw, region = self.region(SIGTSTP, cls=_ClearHook)
        region.hook = True
        region.draw(["row one"])
        self.assertEqual(len(self.stops), 1)
        self.assertTrue(self.stops[0].endswith(term.SHOW_CURSOR), repr(self.stops[0][-20:]))

    @unittest.skipIf(SIGTSTP is None, "no SIGTSTP here")
    def test_a_second_sigtstp_in_the_stops_own_show_joins_that_stop(self):
        raw, region = self.region(SIGTSTP, armed=False)
        region.draw(["row one"])
        raw.armed = True
        signal.raise_signal(SIGTSTP)
        self.assertEqual(len(self.stops), 1)
        self.assertTrue(self.stops[0].endswith(term.SHOW_CURSOR), repr(self.stops[0][-20:]))

    def _stop_then_continue(self):
        """The caller's ^Z handler stands in for the stop, and `fg` is a SIGCONT raised in it."""
        def stop(signum, _frame):
            self.stops.append(self.raw.text())
            signal.raise_signal(SIGCONT)
        signal.signal(SIGTSTP, stop)

    @unittest.skipIf(SIGTSTP is None or SIGCONT is None, "no SIGTSTP or SIGCONT here")
    def test_a_sigtstp_in_closes_write_then_fg_leaves_the_cursor_shown(self):
        self._stop_then_continue()
        raw, region = self.region(SIGTSTP, armed=False)
        region.draw(["row one"])
        raw.armed = True
        region.close()
        self.assertEqual((len(self.stops), len(self.conts)), (1, 1))
        self.assertEqual(_last_cursor(raw.text()), "show", repr(raw.text()[-20:]))

    @unittest.skipIf(SIGTSTP is None or SIGCONT is None, "no SIGTSTP or SIGCONT here")
    def test_a_sigtstp_in_a_with_blocks_closing_write_then_fg_leaves_the_cursor_shown(self):
        self._stop_then_continue()
        raw, region = self.region(SIGTSTP, armed=False)
        with region:
            region.draw(["row one"])
            raw.armed = True
        self.assertEqual((len(self.stops), len(self.conts)), (1, 1))
        self.assertEqual(_last_cursor(raw.text()), "show", repr(raw.text()[-20:]))

    def _child_ends_by(self, name):
        """A child whose previous handler for `name` is the default action gets that signal
        inside its draw's write: it ends by the signal, and the last cursor escape it wrote to
        its stdout is a show."""
        code = textwrap.dedent("""
            import signal, sys
            sys.path.insert(0, %r)
            sys.path.insert(0, %r)
            import test_cw5_term_signal as t
            sig = getattr(signal, %r)
            signal.signal(sig, signal.SIG_DFL)
            raw, region = t._region(sig, fd=1)
            region.draw(["row one"])
            sys.exit(3)
        """ % (LIB, HERE, name))
        p = subprocess.run([PY, "-c", code], capture_output=True, timeout=60)
        out, err = p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
        self.assertEqual(p.returncode, -getattr(signal, name), err)
        self.assertNotIn("reentrant", err)
        self.assertEqual(_last_cursor(out), "show", repr(out[-20:]))
        self.assertIn("row one", out)

    def test_a_default_sigterm_in_the_draws_write_shows_the_cursor_then_ends_by_the_signal(self):
        self._child_ends_by("SIGTERM")

    def test_a_default_sigint_in_the_draws_write_shows_the_cursor_then_ends_by_the_signal(self):
        self._child_ends_by("SIGINT")


class OutsideAWriteTest(_Signals):
    def test_a_sigint_between_draws_shows_the_cursor_at_once(self):
        raw, region = self.region(signal.SIGINT, armed=False)
        region.draw(["row one"])
        with self.assertRaises(KeyboardInterrupt):
            signal.raise_signal(signal.SIGINT)
        self.assertTrue(raw.text().endswith(term.SHOW_CURSOR))
        n = len(raw.data)
        region.close()
        self.assertEqual(len(raw.data), n)

    def test_a_sigterm_between_draws_shows_the_cursor_then_goes_to_the_previous_handler(self):
        got = []
        signal.signal(signal.SIGTERM, lambda signum, _frame: got.append(self.raw.text()))
        raw, region = self.region(signal.SIGTERM, armed=False)
        region.draw(["row one"])
        signal.raise_signal(signal.SIGTERM)
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0].endswith(term.SHOW_CURSOR))

    @unittest.skipIf(SIGTSTP is None, "no SIGTSTP here")
    def test_a_sigtstp_between_draws_shows_the_cursor_then_stops(self):
        raw, region = self.region(SIGTSTP, armed=False)
        region.draw(["row one"])
        signal.raise_signal(SIGTSTP)
        self.assertEqual(len(self.stops), 1)
        self.assertTrue(self.stops[0].endswith(term.SYNC_END + term.SHOW_CURSOR))

    @unittest.skipIf(SIGTSTP is None or SIGCONT is None, "no SIGTSTP or SIGCONT here")
    def test_a_sigcont_between_draws_hides_the_cursor_at_once(self):
        raw, region = self.region(SIGCONT, armed=False)
        region.draw(["row one"])
        signal.raise_signal(SIGTSTP)
        signal.raise_signal(SIGCONT)
        self.assertEqual(len(self.conts), 1)
        self.assertTrue(self.conts[0].endswith(term.SHOW_CURSOR + term.HIDE_CURSOR))
        region.close()
        self.assertTrue(raw.text().endswith(term.SHOW_CURSOR))


if __name__ == "__main__":
    unittest.main()
