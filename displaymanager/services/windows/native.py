"""Raw ctypes bindings to the Windows display APIs (user32).

Nothing in here knows about the app. Higher level modules (gdi.py,
displayconfig.py) wrap these into friendlier functions.
"""
import ctypes
from ctypes import POINTER, Structure, Union, byref, sizeof  # noqa: F401
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)

UINT32 = ctypes.c_uint32
UINT64 = ctypes.c_uint64
LONG = ctypes.c_long

# ---------------------------------------------------------------- constants
# EnumDisplayDevices / DISPLAY_DEVICE.StateFlags
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x1
DISPLAY_DEVICE_ACTIVE = 0x1          # monitor child: active (StateFlags of a child device)
DISPLAY_DEVICE_MIRRORING_DRIVER = 0x8
DISPLAY_DEVICE_PRIMARY_DEVICE = 0x4
EDD_GET_DEVICE_INTERFACE_NAME = 0x1

# EnumDisplaySettings
ENUM_CURRENT_SETTINGS = -1
ENUM_REGISTRY_SETTINGS = -2

# DEVMODE.dmFields
DM_POSITION = 0x20
DM_DISPLAYORIENTATION = 0x80
DM_BITSPERPEL = 0x40000
DM_PELSWIDTH = 0x80000
DM_PELSHEIGHT = 0x100000
DM_DISPLAYFREQUENCY = 0x400000

# ChangeDisplaySettingsEx flags
CDS_UPDATEREGISTRY = 0x1
CDS_TEST = 0x2
CDS_SET_PRIMARY = 0x10
CDS_NORESET = 0x10000000

# ChangeDisplaySettingsEx results
DISP_CHANGE_SUCCESSFUL = 0
DISP_CHANGE_RESTART = 1
DISP_CHANGE_FAILED = -1
DISP_CHANGE_BADMODE = -2
DISP_CHANGE_NOTUPDATED = -3
DISP_CHANGE_BADFLAGS = -4
DISP_CHANGE_BADPARAM = -5
DISP_CHANGE_BADDUALVIEW = -6

# QueryDisplayConfig
QDC_ALL_PATHS = 0x1
QDC_ONLY_ACTIVE_PATHS = 0x2

# SetDisplayConfig
SDC_TOPOLOGY_INTERNAL = 0x1
SDC_TOPOLOGY_CLONE = 0x2
SDC_TOPOLOGY_EXTEND = 0x4
SDC_TOPOLOGY_EXTERNAL = 0x8
SDC_USE_SUPPLIED_DISPLAY_CONFIG = 0x20
SDC_USE_DATABASE_CURRENT = 0xF
SDC_APPLY = 0x80
SDC_SAVE_TO_DATABASE = 0x200
SDC_ALLOW_CHANGES = 0x400
SDC_FORCE_MODE_ENUMERATION = 0x1000

ERROR_INSUFFICIENT_BUFFER = 122

DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME = 1
DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME = 2


# ------------------------------------------------------------------ structs
class LUID(Structure):
    _fields_ = [("LowPart", wt.DWORD), ("HighPart", wt.LONG)]


class POINTL(Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


class _DmPrinter(Structure):
    _fields_ = [(n, ctypes.c_short) for n in (
        "dmOrientation", "dmPaperSize", "dmPaperLength", "dmPaperWidth",
        "dmScale", "dmCopies", "dmDefaultSource", "dmPrintQuality")]


class _DmDisplay(Structure):
    _fields_ = [("dmPosition", POINTL),
                ("dmDisplayOrientation", wt.DWORD),
                ("dmDisplayFixedOutput", wt.DWORD)]


class _DmUnion(Union):
    _anonymous_ = ("printer", "display")
    _fields_ = [("printer", _DmPrinter), ("display", _DmDisplay)]


class DEVMODEW(Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("dmDeviceName", wt.WCHAR * 32),
        ("dmSpecVersion", wt.WORD),
        ("dmDriverVersion", wt.WORD),
        ("dmSize", wt.WORD),
        ("dmDriverExtra", wt.WORD),
        ("dmFields", wt.DWORD),
        ("u", _DmUnion),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", wt.WCHAR * 32),
        ("dmLogPixels", wt.WORD),
        ("dmBitsPerPel", wt.DWORD),
        ("dmPelsWidth", wt.DWORD),
        ("dmPelsHeight", wt.DWORD),
        ("dmDisplayFlags", wt.DWORD),
        ("dmDisplayFrequency", wt.DWORD),
        ("dmICMMethod", wt.DWORD),
        ("dmICMIntent", wt.DWORD),
        ("dmMediaType", wt.DWORD),
        ("dmDitherType", wt.DWORD),
        ("dmReserved1", wt.DWORD),
        ("dmReserved2", wt.DWORD),
        ("dmPanningWidth", wt.DWORD),
        ("dmPanningHeight", wt.DWORD),
    ]


assert sizeof(DEVMODEW) == 220, "DEVMODEW layout mismatch"


class DISPLAY_DEVICEW(Structure):
    _fields_ = [
        ("cb", wt.DWORD),
        ("DeviceName", wt.WCHAR * 32),
        ("DeviceString", wt.WCHAR * 128),
        ("StateFlags", wt.DWORD),
        ("DeviceID", wt.WCHAR * 128),
        ("DeviceKey", wt.WCHAR * 128),
    ]


class RATIONAL(Structure):
    _fields_ = [("Numerator", UINT32), ("Denominator", UINT32)]


class REGION2D(Structure):
    _fields_ = [("cx", UINT32), ("cy", UINT32)]


class PATH_SOURCE_INFO(Structure):
    _fields_ = [("adapterId", LUID), ("id", UINT32),
                ("modeInfoIdx", UINT32), ("statusFlags", UINT32)]


class PATH_TARGET_INFO(Structure):
    _fields_ = [("adapterId", LUID), ("id", UINT32), ("modeInfoIdx", UINT32),
                ("outputTechnology", UINT32), ("rotation", UINT32),
                ("scaling", UINT32), ("refreshRate", RATIONAL),
                ("scanLineOrdering", UINT32), ("targetAvailable", ctypes.c_int32),
                ("statusFlags", UINT32)]


class PATH_INFO(Structure):
    _fields_ = [("sourceInfo", PATH_SOURCE_INFO),
                ("targetInfo", PATH_TARGET_INFO), ("flags", UINT32)]


class VIDEO_SIGNAL_INFO(Structure):
    _fields_ = [("pixelRate", UINT64), ("hSyncFreq", RATIONAL),
                ("vSyncFreq", RATIONAL), ("activeSize", REGION2D),
                ("totalSize", REGION2D), ("videoStandard", UINT32),
                ("scanLineOrdering", UINT32)]


class _TargetMode(Structure):
    _fields_ = [("targetVideoSignalInfo", VIDEO_SIGNAL_INFO)]


class _SourceMode(Structure):
    _fields_ = [("width", UINT32), ("height", UINT32),
                ("pixelFormat", UINT32), ("position", POINTL)]


class _DesktopImage(Structure):
    _fields_ = [("PathSourceSize", POINTL), ("DesktopImageRegion", wt.RECT),
                ("DesktopImageClip", wt.RECT)]


class _ModeUnion(Union):
    _fields_ = [("targetMode", _TargetMode), ("sourceMode", _SourceMode),
                ("desktopImageInfo", _DesktopImage)]


class MODE_INFO(Structure):
    _fields_ = [("infoType", UINT32), ("id", UINT32), ("adapterId", LUID),
                ("u", _ModeUnion)]


assert sizeof(PATH_INFO) == 72, "DISPLAYCONFIG_PATH_INFO layout mismatch"
assert sizeof(MODE_INFO) == 64, "DISPLAYCONFIG_MODE_INFO layout mismatch"


class DEVICE_INFO_HEADER(Structure):
    _fields_ = [("type", UINT32), ("size", UINT32),
                ("adapterId", LUID), ("id", UINT32)]


class SOURCE_DEVICE_NAME(Structure):
    _fields_ = [("header", DEVICE_INFO_HEADER),
                ("viewGdiDeviceName", wt.WCHAR * 32)]


class TARGET_DEVICE_NAME(Structure):
    _fields_ = [("header", DEVICE_INFO_HEADER), ("flags", UINT32),
                ("outputTechnology", UINT32), ("edidManufactureId", ctypes.c_uint16),
                ("edidProductCodeId", ctypes.c_uint16),
                ("connectorInstance", UINT32),
                ("monitorFriendlyDeviceName", wt.WCHAR * 64),
                ("monitorDevicePath", wt.WCHAR * 128)]


# ---------------------------------------------------------------- functions
user32.EnumDisplayDevicesW.argtypes = [wt.LPCWSTR, wt.DWORD, POINTER(DISPLAY_DEVICEW), wt.DWORD]
user32.EnumDisplayDevicesW.restype = wt.BOOL

user32.EnumDisplaySettingsExW.argtypes = [wt.LPCWSTR, wt.DWORD, POINTER(DEVMODEW), wt.DWORD]
user32.EnumDisplaySettingsExW.restype = wt.BOOL

user32.ChangeDisplaySettingsExW.argtypes = [wt.LPCWSTR, POINTER(DEVMODEW), wt.HWND, wt.DWORD, wt.LPVOID]
user32.ChangeDisplaySettingsExW.restype = LONG

user32.GetDisplayConfigBufferSizes.argtypes = [UINT32, POINTER(UINT32), POINTER(UINT32)]
user32.GetDisplayConfigBufferSizes.restype = LONG

user32.QueryDisplayConfig.argtypes = [UINT32, POINTER(UINT32), POINTER(PATH_INFO),
                                      POINTER(UINT32), POINTER(MODE_INFO), ctypes.c_void_p]
user32.QueryDisplayConfig.restype = LONG

user32.SetDisplayConfig.argtypes = [UINT32, POINTER(PATH_INFO), UINT32, POINTER(MODE_INFO), UINT32]
user32.SetDisplayConfig.restype = LONG

user32.DisplayConfigGetDeviceInfo.argtypes = [ctypes.c_void_p]
user32.DisplayConfigGetDeviceInfo.restype = LONG


# ---------------------------------------------------------------- SendInput
INPUT_MOUSE = 0

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79


class MOUSEINPUT(Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _InputUnion(Union):
    # Real union: KEYBDINPUT is the same size as MOUSEINPUT on x64 (24 bytes
    # after alignment), so sizeof(INPUT) is 40 on 64-bit and 28 on 32-bit.
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _InputUnion)]


user32.SendInput.argtypes = [wt.UINT, POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wt.UINT

user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int


class _POINT(Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


user32.ReleaseCapture.argtypes = []
user32.ReleaseCapture.restype = wt.BOOL
user32.GetCursorPos.argtypes = [POINTER(_POINT)]
user32.GetCursorPos.restype = wt.BOOL
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wt.BOOL
user32.ClipCursor.argtypes = [POINTER(wt.RECT)]
user32.ClipCursor.restype = wt.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

VK_LBUTTON = 0x01
VK_RBUTTON = 0x02
VK_MBUTTON = 0x04
