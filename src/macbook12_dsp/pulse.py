"""Direct ctypes libpulse.so.0 C-API client for zero-fork PipeWire/PulseAudio control."""

import ctypes as ct
import ctypes.util
import threading

_PA_CONTEXT_READY = 4
_PA_CONTEXT_FAILED = 5
_PA_CONTEXT_TERMINATED = 6
_PA_VOLUME_NORM = 0x10000

class _CVolume(ct.Structure):
    _fields_ = [("channels", ct.c_uint8), ("values", ct.c_uint32 * 32)]

class _PortInfo(ct.Structure):
    _fields_ = [("name", ct.c_char_p), ("description", ct.c_char_p), ("priority", ct.c_uint32), ("available", ct.c_int)]

class _SinkInfo(ct.Structure):
    _fields_ = [
        ("name", ct.c_char_p), ("index", ct.c_uint32), ("description", ct.c_char_p),
        ("sample_spec", ct.c_byte * 12), ("channel_map", ct.c_byte * 132),
        ("owner_module", ct.c_uint32), ("volume", _CVolume), ("mute", ct.c_int),
        ("monitor_source", ct.c_uint32), ("monitor_source_name", ct.c_char_p),
        ("latency", ct.c_uint64), ("driver", ct.c_char_p), ("flags", ct.c_int),
        ("proplist", ct.c_void_p), ("configured_latency", ct.c_uint64), ("base_volume", ct.c_uint32),
        ("state", ct.c_int), ("n_volume_steps", ct.c_uint32), ("card", ct.c_uint32),
        ("n_ports", ct.c_uint32), ("ports", ct.POINTER(ct.POINTER(_PortInfo))),
        ("active_port", ct.POINTER(_PortInfo)), ("n_formats", ct.c_uint8), ("formats", ct.c_void_p),
    ]

class _ServerInfo(ct.Structure):
    _fields_ = [
        ("user_name", ct.c_char_p), ("host_name", ct.c_char_p), ("server_version", ct.c_char_p),
        ("server_name", ct.c_char_p), ("sample_spec", ct.c_byte * 12),
        ("default_sink_name", ct.c_char_p), ("default_source_name", ct.c_char_p),
    ]

class _SinkInputInfo(ct.Structure):
    _fields_ = [
        ("index", ct.c_uint32), ("name", ct.c_char_p), ("owner_module", ct.c_uint32),
        ("client", ct.c_uint32), ("sink", ct.c_uint32), ("sample_spec", ct.c_byte * 12),
        ("channel_map", ct.c_byte * 132), ("volume", _CVolume), ("buffer_usec", ct.c_uint64),
        ("sink_usec", ct.c_uint64), ("resample_method", ct.c_char_p), ("driver", ct.c_char_p),
        ("mute", ct.c_int), ("proplist", ct.c_void_p),
    ]

class _SourceOutputInfo(ct.Structure):
    _fields_ = [
        ("index", ct.c_uint32), ("name", ct.c_char_p), ("owner_module", ct.c_uint32),
        ("client", ct.c_uint32), ("source", ct.c_uint32),
    ]

_NOTIFY_CB = ct.CFUNCTYPE(None, ct.c_void_p, ct.c_void_p)
_SUCCESS_CB = ct.CFUNCTYPE(None, ct.c_void_p, ct.c_int, ct.c_void_p)
_SERVER_CB = ct.CFUNCTYPE(None, ct.c_void_p, ct.POINTER(_ServerInfo), ct.c_void_p)
_SINK_CB = ct.CFUNCTYPE(None, ct.c_void_p, ct.POINTER(_SinkInfo), ct.c_int, ct.c_void_p)
_SI_CB = ct.CFUNCTYPE(None, ct.c_void_p, ct.POINTER(_SinkInputInfo), ct.c_int, ct.c_void_p)
_SO_CB = ct.CFUNCTYPE(None, ct.c_void_p, ct.POINTER(_SourceOutputInfo), ct.c_int, ct.c_void_p)

class PulseClient:
    """Thread-safe synchronous wrapper over libpulse pa_threaded_mainloop."""

    def __init__(self, app_name: str = "macbook12-dsp"):
        lib_path = ctypes.util.find_library("pulse") or "libpulse.so.0"
        self.lib = ct.CDLL(lib_path)
        self._bind()
        self._lock = threading.Lock()
        self._ml = None
        self._ctx = None
        self._app = app_name.encode()

    def _bind(self):
        L = self.lib
        L.pa_threaded_mainloop_new.restype = ct.c_void_p
        L.pa_threaded_mainloop_get_api.argtypes = [ct.c_void_p]; L.pa_threaded_mainloop_get_api.restype = ct.c_void_p
        L.pa_threaded_mainloop_start.argtypes = [ct.c_void_p]
        L.pa_threaded_mainloop_stop.argtypes = [ct.c_void_p]
        L.pa_threaded_mainloop_free.argtypes = [ct.c_void_p]
        L.pa_threaded_mainloop_lock.argtypes = [ct.c_void_p]
        L.pa_threaded_mainloop_unlock.argtypes = [ct.c_void_p]
        L.pa_threaded_mainloop_wait.argtypes = [ct.c_void_p]
        L.pa_threaded_mainloop_signal.argtypes = [ct.c_void_p, ct.c_int]
        L.pa_context_new.argtypes = [ct.c_void_p, ct.c_char_p]; L.pa_context_new.restype = ct.c_void_p
        L.pa_context_set_state_callback.argtypes = [ct.c_void_p, _NOTIFY_CB, ct.c_void_p]
        L.pa_context_connect.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_int, ct.c_void_p]
        L.pa_context_get_state.argtypes = [ct.c_void_p]; L.pa_context_get_state.restype = ct.c_int
        L.pa_context_disconnect.argtypes = [ct.c_void_p]
        L.pa_context_unref.argtypes = [ct.c_void_p]
        L.pa_operation_get_state.argtypes = [ct.c_void_p]; L.pa_operation_get_state.restype = ct.c_int
        L.pa_operation_unref.argtypes = [ct.c_void_p]
        L.pa_context_get_server_info.argtypes = [ct.c_void_p, _SERVER_CB, ct.c_void_p]; L.pa_context_get_server_info.restype = ct.c_void_p
        L.pa_context_get_sink_info_list.argtypes = [ct.c_void_p, _SINK_CB, ct.c_void_p]; L.pa_context_get_sink_info_list.restype = ct.c_void_p
        L.pa_context_get_sink_info_by_name.argtypes = [ct.c_void_p, ct.c_char_p, _SINK_CB, ct.c_void_p]; L.pa_context_get_sink_info_by_name.restype = ct.c_void_p
        L.pa_context_set_default_sink.argtypes = [ct.c_void_p, ct.c_char_p, _SUCCESS_CB, ct.c_void_p]; L.pa_context_set_default_sink.restype = ct.c_void_p
        L.pa_context_set_default_source.argtypes = [ct.c_void_p, ct.c_char_p, _SUCCESS_CB, ct.c_void_p]; L.pa_context_set_default_source.restype = ct.c_void_p
        L.pa_context_set_sink_mute_by_name.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_int, _SUCCESS_CB, ct.c_void_p]; L.pa_context_set_sink_mute_by_name.restype = ct.c_void_p
        L.pa_context_set_sink_volume_by_name.argtypes = [ct.c_void_p, ct.c_char_p, ct.POINTER(_CVolume), _SUCCESS_CB, ct.c_void_p]; L.pa_context_set_sink_volume_by_name.restype = ct.c_void_p
        L.pa_context_get_sink_input_info_list.argtypes = [ct.c_void_p, _SI_CB, ct.c_void_p]; L.pa_context_get_sink_input_info_list.restype = ct.c_void_p
        L.pa_context_move_sink_input_by_name.argtypes = [ct.c_void_p, ct.c_uint32, ct.c_char_p, _SUCCESS_CB, ct.c_void_p]; L.pa_context_move_sink_input_by_name.restype = ct.c_void_p
        L.pa_context_get_source_output_info_list.argtypes = [ct.c_void_p, _SO_CB, ct.c_void_p]; L.pa_context_get_source_output_info_list.restype = ct.c_void_p
        L.pa_context_move_source_output_by_name.argtypes = [ct.c_void_p, ct.c_uint32, ct.c_char_p, _SUCCESS_CB, ct.c_void_p]; L.pa_context_move_source_output_by_name.restype = ct.c_void_p
        L.pa_proplist_gets.argtypes = [ct.c_void_p, ct.c_char_p]; L.pa_proplist_gets.restype = ct.c_char_p

    def connect(self) -> bool:
        if self._ctx:
            return True
        L = self.lib
        self._ml = L.pa_threaded_mainloop_new()
        api = L.pa_threaded_mainloop_get_api(self._ml)
        self._ctx = L.pa_context_new(api, self._app)
        self._state_cb = _NOTIFY_CB(lambda c, u: L.pa_threaded_mainloop_signal(self._ml, 0))
        L.pa_context_set_state_callback(self._ctx, self._state_cb, None)
        L.pa_threaded_mainloop_lock(self._ml)
        L.pa_threaded_mainloop_start(self._ml)
        L.pa_context_connect(self._ctx, None, 0, None)
        while True:
            st = L.pa_context_get_state(self._ctx)
            if st == _PA_CONTEXT_READY:
                L.pa_threaded_mainloop_unlock(self._ml)
                return True
            if st in (_PA_CONTEXT_FAILED, _PA_CONTEXT_TERMINATED):
                L.pa_threaded_mainloop_unlock(self._ml)
                self.close()
                return False
            L.pa_threaded_mainloop_wait(self._ml)

    def close(self):
        L = self.lib
        if self._ml:
            L.pa_threaded_mainloop_stop(self._ml)
        if self._ctx:
            L.pa_context_disconnect(self._ctx)
            L.pa_context_unref(self._ctx)
            self._ctx = None
        if self._ml:
            L.pa_threaded_mainloop_free(self._ml)
            self._ml = None

    def _run_op(self, fn):
        with self._lock:
            if not self.connect():
                return
            L = self.lib
            L.pa_threaded_mainloop_lock(self._ml)
            try:
                op = fn(self._ctx, lambda: L.pa_threaded_mainloop_signal(self._ml, 0))
                if not op:
                    return
                while L.pa_operation_get_state(op) == 0:
                    L.pa_threaded_mainloop_wait(self._ml)
                L.pa_operation_unref(op)
                self._cb = None
            finally:
                L.pa_threaded_mainloop_unlock(self._ml)

    def get_defaults(self) -> tuple[str, str]:
        res = ["", ""]
        def _issue(ctx, sig):
            self._cb = _SERVER_CB(lambda c, info, u: (
                res.__setitem__(0, info.contents.default_sink_name.decode() if info and info.contents.default_sink_name else ""),
                res.__setitem__(1, info.contents.default_source_name.decode() if info and info.contents.default_source_name else ""),
                sig()
            ))
            return self.lib.pa_context_get_server_info(ctx, self._cb, None)
        self._run_op(_issue)
        return res[0], res[1]

    def get_hw_sink_and_port(self, prefix: str) -> tuple[str | None, str]:
        found = [None, "analog-output-speaker"]
        def _issue(ctx, sig):
            def _on_sink(c, info, eol, u):
                if eol or not info:
                    sig(); return
                name = info.contents.name.decode() if info.contents.name else ""
                if name.startswith(prefix):
                    found[0] = name
                    if info.contents.active_port and info.contents.active_port.contents.name:
                        found[1] = info.contents.active_port.contents.name.decode()
            self._cb = _SINK_CB(_on_sink)
            return self.lib.pa_context_get_sink_info_list(ctx, self._cb, None)
        self._run_op(_issue)
        return found[0], found[1]

    def get_sink_vol_and_mute(self, sink_name: str) -> tuple[float, bool]:
        res = [75.0, False]
        def _issue(ctx, sig):
            def _on_sink(c, info, eol, u):
                if eol or not info:
                    sig(); return
                v = info.contents.volume
                if v.channels > 0:
                    avg = sum(v.values[i] for i in range(v.channels)) / v.channels
                    res[0] = round((avg / _PA_VOLUME_NORM) * 100.0, 2)
                res[1] = bool(info.contents.mute)
            self._cb = _SINK_CB(_on_sink)
            return self.lib.pa_context_get_sink_info_by_name(ctx, sink_name.encode(), self._cb, None)
        self._run_op(_issue)
        return res[0], res[1]

    def _ok_cb(self, sig):
        self._cb = _SUCCESS_CB(lambda c, s, u: sig())
        return self._cb

    def set_default_sink(self, name: str):
        self._run_op(lambda ctx, sig: self.lib.pa_context_set_default_sink(ctx, name.encode(), self._ok_cb(sig), None))

    def set_default_source(self, name: str):
        self._run_op(lambda ctx, sig: self.lib.pa_context_set_default_source(ctx, name.encode(), self._ok_cb(sig), None))

    def set_sink_mute(self, name: str, mute: bool):
        self._run_op(lambda ctx, sig: self.lib.pa_context_set_sink_mute_by_name(ctx, name.encode(), int(mute), self._ok_cb(sig), None))

    def set_sink_unity_volume(self, name: str, channels: int = 4):
        cv = _CVolume(channels=channels)
        for i in range(channels):
            cv.values[i] = _PA_VOLUME_NORM
        self._run_op(lambda ctx, sig: self.lib.pa_context_set_sink_volume_by_name(ctx, name.encode(), ct.byref(cv), self._ok_cb(sig), None))

    def get_active_client_apps(self) -> list[str]:
        apps = []
        def _list(ctx, sig):
            def _on_si(c, info, eol, u):
                if eol or not info:
                    sig(); return
                raw = self.lib.pa_proplist_gets(info.contents.proplist, b'application.name') if info.contents.proplist else None
                name = raw.decode(errors='ignore') if raw else ''
                if name and 'pipewire' not in name.lower():
                    apps.append(name)
            self._cb = _SI_CB(_on_si)
            return self.lib.pa_context_get_sink_input_info_list(ctx, self._cb, None)
        self._run_op(_list)
        return apps

    def move_all_sink_inputs(self, sink_name: str):
        idxs = []
        def _list(ctx, sig):
            self._cb = _SI_CB(lambda c, info, eol, u: (sig() if (eol or not info) else idxs.append(info.contents.index)))
            return self.lib.pa_context_get_sink_input_info_list(ctx, self._cb, None)
        self._run_op(_list)
        for idx in idxs:
            self._run_op(lambda ctx, sig, i=idx: self.lib.pa_context_move_sink_input_by_name(ctx, i, sink_name.encode(), self._ok_cb(sig), None))

    def move_all_source_outputs(self, source_name: str):
        idxs = []
        def _list(ctx, sig):
            def _on_so(c, info, eol, u):
                if eol or not info:
                    sig(); return
                n = info.contents.name.decode() if info.contents.name else ""
                if "macbook12" not in n:
                    idxs.append(info.contents.index)
            self._cb = _SO_CB(_on_so)
            return self.lib.pa_context_get_source_output_info_list(ctx, self._cb, None)
        self._run_op(_list)
        for idx in idxs:
            self._run_op(lambda ctx, sig, i=idx: self.lib.pa_context_move_source_output_by_name(ctx, i, source_name.encode(), self._ok_cb(sig), None))
