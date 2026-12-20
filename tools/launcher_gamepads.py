"""SDL3 input preview for the launcher, using the same device model as ReXGlue."""

import ctypes as C
import ctypes.util
import os


GAMEPAD = 0x2000
BUTTONS = ("A", "B", "X", "Y", "Voltar", "Guia", "Start", "L3", "R3", "LB", "RB",
           "Direcional ↑", "Direcional ↓", "Direcional ←", "Direcional →")
AXES = ("Esquerdo X", "Esquerdo Y", "Direito X", "Direito Y", "LT", "RT")


class Gamepads:
    def __init__(self, mappings=None):
        library = ctypes.util.find_library("SDL3") or "libSDL3.so.0"
        self.sdl = C.CDLL(library)
        self.pad = None
        self.instance = None
        pointer = C.c_void_p
        joystick_id = C.c_uint32
        signatures = {
            "InitSubSystem": (C.c_bool, joystick_id),
            "QuitSubSystem": (None, joystick_id),
            "GetError": (C.c_char_p,),
            "SetGamepadEventsEnabled": (None, C.c_bool),
            "SetJoystickEventsEnabled": (None, C.c_bool),
            "UpdateGamepads": (None,),
            "GetJoysticks": (C.POINTER(joystick_id), C.POINTER(C.c_int)),
            "GetJoystickNameForID": (C.c_char_p, joystick_id),
            "IsGamepad": (C.c_bool, joystick_id),
            "OpenGamepad": (pointer, joystick_id),
            "CloseGamepad": (None, pointer),
            "GetGamepadButton": (C.c_bool, pointer, C.c_int),
            "GetGamepadAxis": (C.c_int16, pointer, C.c_int),
            "RumbleGamepad": (C.c_bool, pointer, C.c_uint16, C.c_uint16, joystick_id),
            "AddGamepadMappingsFromIO": (C.c_int, pointer, C.c_bool),
            "IOFromFile": (pointer, C.c_char_p, C.c_char_p),
            "free": (None, pointer),
        }
        for name, (result, *args) in signatures.items():
            fn = getattr(self.sdl, "SDL_" + name)
            fn.restype = result
            fn.argtypes = args
        if not self.sdl.SDL_InitSubSystem(GAMEPAD):
            raise OSError(self.error())
        self.sdl.SDL_SetGamepadEventsEnabled(False)
        self.sdl.SDL_SetJoystickEventsEnabled(False)
        if mappings and os.path.isfile(mappings):
            stream = self.sdl.SDL_IOFromFile(os.fsencode(mappings), b"rb")
            if not stream or self.sdl.SDL_AddGamepadMappingsFromIO(stream, True) < 0:
                self.close()
                raise OSError("Não foi possível ler o perfil SDL configurado no jogo.")

    def error(self):
        return self.sdl.SDL_GetError().decode("utf-8", errors="replace")

    def devices(self):
        self.sdl.SDL_UpdateGamepads()
        count = C.c_int()
        ids = self.sdl.SDL_GetJoysticks(C.byref(count))
        try:
            return [(index, (self.sdl.SDL_GetJoystickNameForID(index) or b"Controle")
                             .decode("utf-8", errors="replace"), self.sdl.SDL_IsGamepad(index))
                    for index in ids[:count.value]] if ids else []
        finally:
            self.sdl.SDL_free(ids)

    def select(self, instance):
        if instance == self.instance:
            return
        if self.pad:
            self.sdl.SDL_CloseGamepad(self.pad)
        self.pad = self.sdl.SDL_OpenGamepad(instance) if instance is not None else None
        self.instance = instance if self.pad else None

    def readings(self):
        if not self.pad:
            return (), (0,) * len(AXES)
        buttons = tuple(label for i, label in enumerate(BUTTONS)
                        if self.sdl.SDL_GetGamepadButton(self.pad, i))
        axes = tuple(self.sdl.SDL_GetGamepadAxis(self.pad, i) for i in range(len(AXES)))
        return buttons, axes

    def rumble(self):
        return self.pad and self.sdl.SDL_RumbleGamepad(self.pad, 18000, 18000, 260)

    def close(self):
        self.select(None)
        self.sdl.SDL_QuitSubSystem(GAMEPAD)
