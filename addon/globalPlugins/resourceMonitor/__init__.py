# Resource Monitor for NVDA
# Presents basic info on CPU load, memory, disk usage, and other resource information.
# Copyright 2013-2026 Alex Hall, Joseph Lee, Kefas Lungu, Beqa Gozalishvili, Tuukka Ojala, Ethin Probst, Kevin Derome
# released under GPL.
# This add-on uses Psutil, licensed under 3-Clause BSD License which is compatible with GPL.
# psutil is included in NVDA 2024.2 and later.

from collections.abc import Mapping
import functools
import ipaddress
import os.path
import socket
import threading
import time
import winsound
from ctypes import addressof, byref, POINTER, string_at, wintypes
from datetime import datetime
from typing import Any, ClassVar
from collections.abc import Callable
import api
import braille
import config
import core
import globalPluginHandler
import queueHandler
import scriptHandler
import speech
import inputCore
import tones
import ui
import winVersion
import wx
from gui import blockAction, guiHelper
from gui.settingsDialogs import NVDASettingsDialog, SettingsPanel
import psutil

# Windows Server systems prior to Server 2025 do not include wlanapi.dll.
try:
	from . import wlanapi

	wlanapiAvailable = True
except (OSError, AttributeError):
	wlanapiAvailable = False
import addonHandler
from .gpu import BaseGpuProvider, GpuTelemetry, collectGpuTelemetry, getGpuProviders, getVendorName

addonHandler.initTranslation()

# Constants and functions useful for various resource usage reporting features

MODULE_DIR = os.path.dirname(__file__)

# Register this add-on's settings with NVDA's configuration system.
# The below path is taken if the add-on confspec was not registered properly
# at add-on install time or missing.
confspec = {
	"layerEntryOnFirstPress": "boolean(default=true)",
	"gpuTempUnit": "string(default=celsius)",
	"memorySizeUnit": "string(default=alternative)",
	"wifiStatusNotification": "option('off', 'message', 'sound', 'both', default='both')",
}
if "resourceMonitor" not in config.conf.spec:
	config.configSections.registerSection("resourceMonitor", confspec, isBaseOnly=True)

# Memory units/anouncements (RAM/disks/GPU memory)

# Styles of size calculation/string composition, do not change!
# Traditional style, Y, K, M, G, B, ...
traditional = [
	(1024.0**10.0, "Q"),
	(1024.0**9.0, "R"),
	(1024.0**8.0, "Y"),
	(1024.0**7.0, "Z"),
	(1024.0**6.0, "E"),
	(1024.0**5.0, "P"),
	(1024.0**4.0, "T"),
	(1024.0**3.0, "G"),
	(1024.0**2.0, "M"),
	(1024.0**1.0, "K"),
	(1024.0**0.0, "B"),
]

# Alternative style (displayed with most PCs): MB, KB, GB, YB, ZB, ...
alternative = [
	(1024.0**10.0, " QB"),
	(1024.0**9.0, " RB"),
	(1024.0**8.0, " YB"),
	(1024.0**7.0, " ZB"),
	(1024.0**6.0, " EB"),
	(1024.0**5.0, " PB"),
	(1024.0**4.0, " TB"),
	(1024.0**3.0, " GB"),
	(1024.0**2.0, " MB"),
	(1024.0**1.0, " KB"),
	(1024.0**0.0, (" byte", " bytes")),
]

# Verbose style: Kilobytes, Megabytes, Gigabytes, ...
verbose = [
	(1024.0**10.0, " quettabytes"),
	(1024.0**9.0, " ronnabytes"),
	(1024.0**8.0, " yottabytes"),
	(1024.0**7.0, " zettabytes"),
	(1024.0**6.0, " exabytes"),
	(1024.0**5.0, (" petabyte", " petabytes")),
	(1024.0**4.0, (" terabyte", " terabytes")),
	(1024.0**3.0, (" gigabyte", " gigabytes")),
	(1024.0**2.0, (" megabyte", " megabytes")),
	(1024.0**1.0, (" kilobyte", " kilobytes")),
	(1024.0**0.0, (" byte", " bytes")),
]

# International Electrotechnical Commission (IEC) style: Ki, Mi, Gi, Ti, ...
iec = [
	(1024.0**10.0, "Qi"),
	(1024.0**9.0, "Ri"),
	(1024.0**8.0, "Yi"),
	(1024.0**7.0, "Zi"),
	(1024.0**6.0, "Ei"),
	(1024.0**5.0, "Pi"),
	(1024.0**4.0, "Ti"),
	(1024.0**3.0, "Gi"),
	(1024.0**2, "Mi"),
	(1024.0**1.0, "Ki"),
	(1024.0**0.0, ""),
]

# International System of Units (Si) style: each unit is 1000 of another (i.e. 1000 KB is 1 MB)
si = [
	(1000.0**10.0, "Q"),
	(1000.0**9.0, "R"),
	(1000.0**8.0, "Y"),
	(1000.0**7.0, "Z"),
	(1000.0**6.0, "E"),
	(1000.0**5.0, "P"),
	(1000.0**4.0, "T"),
	(1000.0**3.0, "G"),
	(1000.0**2.0, "M"),
	(1000.0**1.0, "K"),
	(1000.0**0.0, "B"),
]

_SIZE_SYSTEMS: dict[str, list[tuple[float, Any]]] = {
	"traditional": traditional,
	"alternative": alternative,
	"verbose": verbose,
	"iec": iec,
	"si": si,
}

def _getMemorySizeSystem() -> list[tuple[float, Any]]:
	return _SIZE_SYSTEMS.get(
		config.conf["resourceMonitor"].get("memorySizeUnit", "alternative"),
		alternative,
	)

def size(bytes: float, system: list[tuple[float, Any]] = traditional) -> str:
	for factor, suffix in system:
		if bytes >= factor:
			break
	amount = bytes / factor
	if isinstance(suffix, tuple):
		singular, multiple = suffix
		if amount == 1.0:
			suffix = singular
		else:
			suffix = multiple
	return f"{amount:.2F}{suffix}"

def tryTrunk(n: float) -> int | float:
	# This method basically removes decimal zeros, so 5.0 will just be 5.
	# If the number ends in anything other than a 0,
	# nothing happens (if the trunkated number is not equal to the decimal).
	if n == int(n):
		return int(n)
	return n

# Network IO (traffic)/speed

_NETWORK_SAMPLE_INTERVAL_MS = 500

def getNetworkCounters() -> dict[str, Any]:
	addresses = psutil.net_if_addrs()
	interfaces = {
		name
		for name, stats in psutil.net_if_stats().items()
		if stats.isup
		and not any(
			address.family in (socket.AF_INET, socket.AF_INET6)
			and ipaddress.ip_address(address.address).is_loopback
			for address in addresses.get(name, ())
		)
	}
	if not interfaces:
		return {}
	counters = psutil.net_io_counters(pernic=True, nowrap=False)
	interfaces &= counters.keys()
	if not interfaces:
		raise RuntimeError("No counters for connected network interfaces")
	return {name: counters[name] for name in interfaces}

def formatNetworkRate(bytesPerSecond: float) -> str:
	sizeSystem = _getMemorySizeSystem()
	if bytesPerSecond < (1000 if sizeSystem is si else 1024):
		amount = round(max(0.0, bytesPerSecond))
		# Translators: Network transfer rate in bytes per second (example: 512 bytes per second).
		return ngettext("{rate} byte per second", "{rate} bytes per second", amount).format(rate=amount)
	# Translators: Network transfer rate in scaled byte units (example: 1.50 MB per second).
	return _("{rate} per second").format(rate=size(bytesPerSecond, sizeSystem))

def formatNetworkTraffic(
	before: Mapping[str, Any],
	after: Mapping[str, Any],
	elapsed: float,
) -> str | None:
	if elapsed <= 0 or not before or before.keys() != after.keys():
		return None
	activeInterfaces: list[tuple[str, float, float]] = []
	for interfaceName, afterStats in after.items():
		beforeStats = before[interfaceName]
		recvDelta = afterStats.bytes_recv - beforeStats.bytes_recv
		sentDelta = afterStats.bytes_sent - beforeStats.bytes_sent
		if recvDelta < 0 or sentDelta < 0:
			return None
		recvRate = recvDelta / elapsed
		sentRate = sentDelta / elapsed
		if round(recvRate) == 0 and round(sentRate) == 0:
			continue
		activeInterfaces.append((interfaceName, recvRate, sentRate))
	if not activeInterfaces:
		# Translators: Reported when no network interface has traffic during sampling.
		return _("No network traffic.")
	activeInterfaces.sort(key=lambda item: (-(item[1] + item[2]), item[0].casefold()))
	return " ".join(
		# Translators: Shows receive and send rates for an active network interface
		# (example: WLAN: receive 1.50 MB per second, send 128.00 KB per second.).
		_("{interface}: receive {receiveRate}, send {sendRate}.").format(
			interface=interfaceName,
			receiveRate=formatNetworkRate(recvRate),
			sendRate=formatNetworkRate(sentRate),
		)
		for interfaceName, recvRate, sentRate in activeInterfaces
	)

# Wi-fi

# Play a message and/or a sound.
# This is mostly used for wi-fi status.
def message(text: str, fileName: str) -> None:
	wifiNotification = config.conf["resourceMonitor"].get("wifiStatusNotification", "both")
	if wifiNotification in ("message", "both"):
		ui.message(text)
	if wifiNotification in ("sound", "both"):
		path = os.path.join(MODULE_DIR, fileName)
		if os.path.exists(path):
			winsound.PlaySound(path, winsound.SND_ASYNC)

try:
	SECURITY_TYPE = {
		wlanapi.DOT11_AUTH_ALGO_80211_OPEN: _("No authentication (Open)"),
		wlanapi.DOT11_AUTH_ALGO_80211_SHARED_KEY: "WEP",
		wlanapi.DOT11_AUTH_ALGO_WPA: "WPA-Enterprise",
		wlanapi.DOT11_AUTH_ALGO_WPA_PSK: "WPA-PSK",
		wlanapi.DOT11_AUTH_ALGO_RSNA: "WPA2-Enterprise",
		wlanapi.DOT11_AUTH_ALGO_RSNA_PSK: "WPA2-PSK",
		wlanapi.DOT11_AUTH_ALGO_WPA3_ENT_192: "WPA3-Enterprise-192bit",
		wlanapi.DOT11_AUTH_ALGO_WPA3_SAE: "WPA3-SAE",
		wlanapi.DOT11_AUTH_ALGO_OWE: "OWE",
		wlanapi.DOT11_AUTH_ALGO_WPA3_ENT: "WPA3-Enterprise",
	}

	@wlanapi.WLAN_NOTIFICATION_CALLBACK
	def notifyHandler(pData: Any, pCtx: Any):
		if pData.contents.NotificationSource != wlanapi.WLAN_NOTIFICATION_SOURCE_ACM:
			return
		match pData.contents.NotificationCode:
			case wlanapi.wlan_notification_acm_connection_complete:
				notificationData = wlanapi.WLAN_CONNECTION_NOTIFICATION_DATA.from_address(
					pData.contents.pData
				)
				if notificationData.wlanReasonCode != wlanapi.ERROR_SUCCESS:
					return
				queueHandler.queueFunction(
					queueHandler.eventQueue,
					message,
					_("Connected to {}").format(_decodeSSID(notificationData.dot11Ssid)),
					"connect.wav",
				)
			case wlanapi.wlan_notification_acm_disconnected:
				notificationData = wlanapi.WLAN_CONNECTION_NOTIFICATION_DATA.from_address(
					pData.contents.pData
				)
				queueHandler.queueFunction(
					queueHandler.eventQueue,
					message,
					_("Disconnected from {}").format(_decodeSSID(notificationData.dot11Ssid)),
					"disconnect.wav",
				)
			case wlanapi.wlan_notification_acm_interface_arrival:
				queueHandler.queueFunction(
					queueHandler.eventQueue, message, _("A wireless device has been enabled"), "connect.wav"
				)
			case wlanapi.wlan_notification_acm_interface_removal:
				queueHandler.queueFunction(
					queueHandler.eventQueue,
					message,
					_("A wireless device has been disabled"),
					"disconnect.wav",
				)
			case _:
				pass
except NameError:
	pass

def customResize(array: Any, newSize: Any):
	return (array._type_ * newSize).from_address(addressof(array))

def _decodeSSID(ssid: Any) -> str:
	ssidLength = min(ssid.SSIDLength, 32)
	ssidBytes = string_at(addressof(ssid) + wlanapi.DOT11_SSID.SSID.offset, ssidLength)
	return ssidBytes.decode("utf-8", errors="replace")

# OS (operating system)/Windows version/info

@functools.lru_cache(maxsize=1)
def getWinVer() -> str:
	# Obtain current Windows version.
	# Windows version info (major.minor.build.servicePack.productType) comes from winVersion.getWinVer.
	currentWinVer = winVersion.getWinVer()
	# Announce actual machine architecture (AMD64, ARM64).
	arch = currentWinVer.processorArchitecture
	# All publicly released Windows releases are represented by a winVersion.WinVersion instance.
	# NVDA uses client release names for "releaseName" attribute.
	# Specifically, NVDA obtains Windows 10/11 release names from Windows Registry.
	winverName = currentWinVer.releaseName
	# Report "Windows Server version" on servers.
	if currentWinVer.productType != "workstation":
		winverName = f"Windows Server {winverName.rpartition(' ')[-1]}"
	# Announce build.revision.
	buildRevision = f"{currentWinVer.build}.{currentWinVer.revision}"
	# Translators: Presents Windows version (example output: "Windows 10 22H2 (AMD64) build 19045.5247").
	info = _("{winVersion} ({cpuBit}) build {build}").format(
		winVersion=winverName, cpuBit=arch, build=buildRevision
	)
	return info

# GPU info (usage/memory)

def formatGpuTemperature(celsiusText: str) -> str:
	# GPU providers report temperature in degrees Celsius as text.
	# Convert it to the user's preferred unit (Celsius or Fahrenheit) for display.
	try:
		celsius = float(celsiusText)
	except (TypeError, ValueError):
		return celsiusText
	unit = config.conf["resourceMonitor"].get("gpuTempUnit", "celsius")
	if unit == "fahrenheit":
		value = celsius * 9.0 / 5.0 + 32.0
		# Translators: Fahrenheit temperature unit symbol appended to a GPU temperature value.
		symbol = _("degrees Fahrenheit")
	else:
		value = celsius
		# Translators: Celsius temperature unit symbol appended to a GPU temperature value.
		symbol = _("degrees Celsius")
	return f"{tryTrunk(round(value, 1))} {symbol}"

def formatGpuMemory(usedMibText: str, totalMibText: str) -> str | None:
	# GPU providers report memory used/total in MiB as text (nvidia-smi's "nounits" output).
	try:
		usedMib = float(usedMibText)
		totalMib = float(totalMibText)
	except (TypeError, ValueError):
		return None
	if totalMib <= 0:
		return None
	usedBytes = usedMib * 1024.0 * 1024.0
	totalBytes = totalMib * 1024.0 * 1024.0
	# Translators: Shows GPU memory usage (example: 2.00 GB of 8.00 GB used (25%)).
	return _("{used} of {total} used ({percent}%)").format(
		used=size(usedBytes, _getMemorySizeSystem()),
		total=size(totalBytes, _getMemorySizeSystem()),
		percent=tryTrunk(round(usedBytes / totalBytes * 100, 1)),
	)

def getGpuLabels(telemetry: list[GpuTelemetry]) -> list[str]:
	# Name each GPU after its vendor (for example "Intel GPU") so GPUs can be told apart.
	# Fall back to a number when the vendor is unknown or has more than one GPU.
	vendors = [getVendorName(item.vendorId) for item in telemetry]
	seen: dict[str | None, int] = {}
	labels = []
	for index, vendor in enumerate(vendors, start=1):
		seen[vendor] = seen.get(vendor, 0) + 1
		if vendor is None:
			# Translators: Names a GPU whose vendor is unknown (example: GPU 1).
			labels.append(_("GPU {gpuNumber}").format(gpuNumber=index))
		elif vendors.count(vendor) == 1:
			# Translators: Names a GPU by its vendor (example: Intel GPU).
			labels.append(_("{vendor} GPU").format(vendor=vendor))
		else:
			# Translators: Names one of several GPUs from the same vendor (example: NVIDIA GPU 2).
			labels.append(_("{vendor} GPU {gpuNumber}").format(vendor=vendor, gpuNumber=seen[vendor]))
	return labels

# Add-on settings

class ResourceMonitorSettingsPanel(SettingsPanel):
	# Translators: Category title for Resource Monitor settings in NVDA's settings dialog.
	title = _("Resource Monitor")

	def makeSettings(self, settingsSizer: wx.BoxSizer) -> None:
		settingsSizerHelper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)

		# Translators: Label for a combo box to select the Resource Monitor layer entry modekey presses.
		layerModeLabelText = _("Lock Resource Monitor &layer when the layer command is pressed:")
		self._layerModeLabels = [
			# Translators: Continuous mode (enter layer mode in one press, report resource info, press Escape to exit)
			_("once"),
			# Translators: Reporting mode (press layer command, report one resource info, exit immediatley,
			# press multiple times to lock the layer; default mode)
			_("repeatedly"),
		]
		self.layerModeList = settingsSizerHelper.addLabeledControl(
			layerModeLabelText,
			wx.Choice,
			choices=self._layerModeLabels,
		)
		currentIndex = 0 if config.conf["resourceMonitor"].get("layerEntryOnFirstPress", True) else 1
		self.layerModeList.SetSelection(currentIndex)

		# Translators: Label for a combo box to select the unit used to report GPU temperature.
		gpuTempUnitLabelText = _("GPU &temperature unit:")
		# Translators: An option in the GPU temperature unit combo box.
		self._gpuTempUnitLabels = [_("Celsius"), _("Fahrenheit")]
		self._gpuTempUnitValues = ["celsius", "fahrenheit"]
		self.gpuTempUnitList = settingsSizerHelper.addLabeledControl(
			gpuTempUnitLabelText,
			wx.Choice,
			choices=self._gpuTempUnitLabels,
		)
		try:
			currentIndex = self._gpuTempUnitValues.index(
				config.conf["resourceMonitor"].get("gpuTempUnit", "celsius")
			)
		except ValueError:
			currentIndex = 0
		self.gpuTempUnitList.SetSelection(currentIndex)

		# Translators: Label for a combo box to select the wi-fi status notification.
		wifiStatusNotificationLabelText = _("&Wi-fi connect/disconnect status notification:")
		# Translators: An option in the wi-fi status notification combo box.
		self._wifiStatusNotificationLabels = [_("off"), _("message"), _("sound"), _("message and sound")]
		self._wifiStatusNotificationValues = ["off", "message", "sound", "both"]
		self.wifiStatusNotificationList = settingsSizerHelper.addLabeledControl(
			wifiStatusNotificationLabelText,
			wx.Choice,
			choices=self._wifiStatusNotificationLabels,
		)
		try:
			currentIndex = self._wifiStatusNotificationValues.index(
				config.conf["resourceMonitor"].get("wifiStatusNotification", "both")
			)
		except ValueError:
			currentIndex = 3  # default is "both"
		self.wifiStatusNotificationList.SetSelection(currentIndex)

		# Translators: Label for a combo box controlling units for memory, disk sizes, and network rates.
		memorySizeUnitLabelText = _("Data unit &notation:")
		self._memorySizeUnitLabels = [
			# Translators: Traditional binary size notation (example: 1K, 1M, 1G).
			_("Traditional (K, M, G)"),
			# Translators: Alternative binary size notation with unit suffix (example: 1 KB, 1 MB, 1 GB).
			_("Alternative (KB, MB, GB)"),
			# Translators: Verbose size notation with full unit names (example: 1 kilobyte, 1 megabyte).
			_("Verbose (kilobytes, megabytes)"),
			# Translators: IEC binary size notation (example: 1Ki, 1Mi, 1Gi).
			_("IEC (Ki, Mi, Gi)"),
			# Translators: SI decimal size notation where 1 KB = 1000 bytes (example: 1K, 1M, 1G).
			_("SI decimal (K, M, G)"),
		]
		self._memorySizeUnitValues = ["traditional", "alternative", "verbose", "iec", "si"]
		self.memorySizeUnitList = settingsSizerHelper.addLabeledControl(
			memorySizeUnitLabelText,
			wx.Choice,
			choices=self._memorySizeUnitLabels,
		)
		try:
			currentIndex = self._memorySizeUnitValues.index(
				config.conf["resourceMonitor"].get("memorySizeUnit", "alternative")
			)
		except ValueError:
			currentIndex = 1  # alternative is the default
		self.memorySizeUnitList.SetSelection(currentIndex)

	def onSave(self) -> None:
		selection = self.layerModeList.GetSelection()
		if selection == wx.NOT_FOUND:
			selection = 0  # default is "pressed once"
		config.conf["resourceMonitor"]["layerEntryOnFirstPress"] = selection == 0
		selection = self.gpuTempUnitList.GetSelection()
		if selection == wx.NOT_FOUND:
			selection = 0
		config.conf["resourceMonitor"]["gpuTempUnit"] = self._gpuTempUnitValues[selection]
		selection = self.wifiStatusNotificationList.GetSelection()
		if selection == wx.NOT_FOUND:
			selection = 3  # default is "both"
		config.conf["resourceMonitor"]["wifiStatusNotification"] = self._wifiStatusNotificationValues[selection]
		selection = self.memorySizeUnitList.GetSelection()
		if selection == wx.NOT_FOUND:
			selection = 1  # default is "alternative"
		config.conf["resourceMonitor"]["memorySizeUnit"] = self._memorySizeUnitValues[selection]


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	# Translators: The gestures category for this add-on in input gestures dialog.
	scriptCategory = _("Resource Monitor")
	_layerEntryGesture = "kb:NVDA+shift+e"
	__layerGestures: ClassVar = {
		"kb:space": "announceResourceSummary",
		"kb:c": "announceProcessorInfo",
		"kb:m": "announceRamInfo",
		"kb:d": "announceDriveInfo",
		"kb:n": "announceNetworkSpeed",
		"kb:w": "wlanStatusReport",
		"kb:o": "announceOSVer",
		"kb:u": "announceUptime",
		"kb:g": "announceGpuInfo",
		"kb:shift+g": "announceGpuMemoryInfo",
		"kb:escape": "layerExit",
	}
	_layerGestureIdentifiers = frozenset(
		inputCore.normalizeGestureIdentifier(identifier)
		for identifier in (*__layerGestures, _layerEntryGesture)
	)
	_lastExecutedLayerScript = None
	_layerExpirationTimer = None

	def __init__(self):
		super().__init__()
		self._isLayerActive = False
		# Layer levels: 0 = off, 1 = report only (repeated key press to lock the layer), 2 = layer locked
		self._layerLevel = 0
		# Gesture handlers can run on NVDA's input thread while sampling runs on the main thread.
		self._networkSampleLock = threading.Lock()
		self._networkSampleToken = 0
		self._networkSamplePending = False
		self._networkCopyRequested = False
		inputCore.decide_executeGesture.register(self._decideExecuteGesture)
		self._gpuProviders: list[BaseGpuProvider] = getGpuProviders()
		NVDASettingsDialog.categoryClasses.append(ResourceMonitorSettingsPanel)
		if not wlanapiAvailable:
			self._client_handle = None
			return
		self._negotiated_version = wintypes.DWORD()
		self._client_handle = wintypes.HANDLE()
		try:
			wlanapi.WlanOpenHandle(
				wlanapi.CLIENT_VERSION_WINDOWS_VISTA_OR_LATER,
				None,
				byref(self._negotiated_version),
				byref(self._client_handle),
			)
			wlanapi.WlanRegisterNotification(
				self._client_handle,
				wlanapi.WLAN_NOTIFICATION_SOURCE_ACM,
				True,
				notifyHandler,
				None,
				None,
				None,
			)
		except OSError:
			pass

	def terminate(self):
		inputCore.decide_executeGesture.unregister(self._decideExecuteGesture)
		self._cancelPendingNetworkSample()
		super().terminate()
		self._gpuProviders.clear()
		if ResourceMonitorSettingsPanel in NVDASettingsDialog.categoryClasses:
			NVDASettingsDialog.categoryClasses.remove(ResourceMonitorSettingsPanel)
		if not self._client_handle:
			return
		self._negotiated_version = None
		try:
			wlanapi.WlanRegisterNotification(
				self._client_handle,
				wlanapi.WLAN_NOTIFICATION_SOURCE_NONE,
				True,
				notifyHandler,
				None,
				None,
				None,
			)
			wlanapi.WlanCloseHandle(
				self._client_handle,
				None,
			)
			self._client_handle = None
		except OSError:
			pass

	def _decideExecuteGesture(self, gesture: inputCore.InputGesture) -> bool:
		"""Exit the command layer before an unrelated gesture is resolved."""
		if gesture.script != self.script_announceNetworkSpeed:
			self._cancelPendingNetworkSample()
		if self._layerLevel == 1:
			gestureScript = gesture.script
			if gestureScript:
				scriptName = scriptHandler.getScriptName(gestureScript)
				if scriptName == "layerEntry":
					# Continue if this is another invocation of layer entry script.
					return True
				# Clear layer gesture bindings after handling the gesture here
				# if entry command must be pressed repeatedly to lock the layer.
				elif scriptName in self.__layerGestures.values():
					if not self._lastExecutedLayerScript:
						self._lastExecutedLayerScript = scriptName
					if scriptName != self._lastExecutedLayerScript:
						self._finishLayer()
					if self._layerExpirationTimer and self._layerExpirationTimer.IsRunning():
						wx.CallAfter(self._layerExpirationTimer.Stop)
					self._layerExpirationTimer = wx.PyTimer(self._finishLayer)
					wx.CallAfter(self._layerExpirationTimer.StartOnce, config.conf["keyboard"]["multiPressTimeout"])
		if (
			self._isLayerActive
			and not gesture.isModifier
			and self._layerGestureIdentifiers.isdisjoint(gesture.normalizedIdentifiers)
		):
			self._finishLayer()
		return True

	def _finishLayer(self) -> None:
		"""Leave the resource monitor command layer."""
		self._isLayerActive = False
		self._layerLevel = 0
		self._lastExecutedLayerScript = None
		for gestureIdentifier in self.__layerGestures:
			try:
				self.removeGestureBinding(gestureIdentifier)
			except KeyError:
				pass

	@scriptHandler.script(
		# Translators: Input help mode message for entering the Resource Monitor command layer.
		description=_("Enter the Resource Monitor command layer."),
		gesture=_layerEntryGesture,
	)
	def script_layerEntry(self, gesture: inputCore.InputGesture):
		if self._isLayerActive and self._layerLevel == 2:
			return
		self.bindGestures(self.__layerGestures)
		self._isLayerActive = True
		self._layerLevel += 1
		if config.conf["resourceMonitor"]["layerEntryOnFirstPress"]:
			self._layerLevel = 2
		tones.beep(100 * self._layerLevel, 10)
		braille.handler.message(_("Resource Monitor"))

	@scriptHandler.script(allowInSleepMode=True)
	def script_layerExit(self, gesture: inputCore.InputGesture):
		"""Exit the Resource Monitor command layer."""
		self._finishLayer()
		tones.beep(120, 100)

	@scriptHandler.script(
		# Translators: Input help mode message about overall system resource info command in Resource Monitor
		description=_(
			"Presents used ram and average processor load. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_announceResourceSummary(self, gesture: inputCore.InputGesture):
		# Translators: presents the overall summary of resource usage, such as CPU load and RAM usage.
		info = _("{ramPercent}% RAM used, CPU at {cpuPercent}%.").format(
			ramPercent=tryTrunk(psutil.virtual_memory()[2]), cpuPercent=tryTrunk(psutil.cpu_percent())
		)
		if scriptHandler.getLastScriptRepeatCount() == 0:
			ui.message(info)
		else:
			api.copyToClip(info, notify=True)

	@scriptHandler.script(
		# Translators: Input help mode message about processor info command in Resource Monitor.
		description=_(
			"Presents the average processor load and the load of each core. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_announceProcessorInfo(self, gesture: inputCore.InputGesture):
		averageLoad = psutil.cpu_percent()
		# Lists load for each core
		perCpuLoad = psutil.cpu_percent(percpu=True)
		coreLoad = [
			# Translators: Shows average load of CPU cores (example: core 1, 50%).
			_("Core {coreNumber}: {corePercent}%").format(coreNumber=core, corePercent=tryTrunk(cpuLoad))
			# Start counting at 1, and even then, all items will be visited.
			for core, cpuLoad in enumerate(perCpuLoad, start=1)
		]
		# Only display average CPU load on single-core systems.
		if psutil.cpu_count() == 1:
			# Translators: Shows average load of the processor on single-core systems.
			info = _("{avgLoad}% CPU load.").format(avgLoad=tryTrunk(averageLoad))
		else:
			# Translators: Shows average load of the processor and the load for each core on multi-core systems.
			info = _("{avgLoad}% average CPU load, {cores}.").format(
				avgLoad=tryTrunk(averageLoad), cores=", ".join(coreLoad)
			)
		if scriptHandler.getLastScriptRepeatCount() == 0:
			ui.message(info)
		else:
			api.copyToClip(info, notify=True)

	@scriptHandler.script(
		# Translators: Input help mode message about memory info command in Resource Monitor.
		description=_(
			"Presents the used and total space for both physical and virtual ram. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_announceRamInfo(self, gesture: inputCore.InputGesture):
		memory = psutil.virtual_memory()
		physicalRamUsed, physicalRamTotal = memory.used, memory.total
		memorySizeSystem = _getMemorySizeSystem()
		# Translators: Shows RAM (physical memory) usage.
		info = _("Physical: {physicalUsed} of {physicalTotal} used ({physicalPercent}%). ").format(
			physicalUsed=size(physicalRamUsed, memorySizeSystem),
			physicalTotal=size(physicalRamTotal, memorySizeSystem),
			physicalPercent=tryTrunk(round(physicalRamUsed / physicalRamTotal * 100, 1)),
		)
		virtualMemory = psutil._psutil_windows.virtual_mem()
		virtualRamUsed, virtualRamTotal = virtualMemory[2] - virtualMemory[3], virtualMemory[2]
		# Translators: Shows virtual memory usage.
		info += _("Virtual: {virtualUsed} of {virtualTotal} used ({virtualPercent}%).").format(
			virtualUsed=size(virtualRamUsed, memorySizeSystem),
			virtualTotal=size(virtualRamTotal, memorySizeSystem),
			virtualPercent=tryTrunk(round(virtualRamUsed / virtualRamTotal * 100, 1)),
		)
		if scriptHandler.getLastScriptRepeatCount() == 0:
			ui.message(info)
		else:
			api.copyToClip(info, notify=True)

	@scriptHandler.script(
		# Translators: Input help message about drive info command in Resource Monitor.
		description=_(
			"Presents the used and total space of the fixed (built-in), removable, and mapped network drives on this computer. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_announceDriveInfo(self, gesture: inputCore.InputGesture):
		# Goes through all registered drives, including mapped network drives, and gives info on each one.
		# psutil.disk_partitions() defaults to all=False, which silently excludes mapped network
		# drives on Windows (they're not considered "physical" devices). Passing all=True brings
		# them back in.
		memorySizeSystem = _getMemorySizeSystem()
		info = []
		for drive in psutil.disk_partitions(all=True):
			# Get info on each one.
			# If and only if Windows says the disk is ready do we query it, in order to avoid
			# a core stack freeze when no disk is inserted into a slot, or a mapped network
			# drive has never been connected.
			# This can be checked by looking for a file system.
			if not drive.fstype:
				continue
			isNetworkDrive = "remote" in drive.opts.split(",")
			try:
				driveInfo = psutil.disk_usage(drive[0])
			except OSError:
				# The drive is registered but currently can't be reached, e.g. an offline
				# mapped network drive whose host is unreachable.
				if isNetworkDrive:
					# Translators: Reported when a mapped network drive is currently unreachable.
					info.append(_("{driveName} (network drive): not available.").format(driveName=drive[0]))
				continue
			# Translators: word used to describe a mapped network drive.
			driveType = _("network") if isNetworkDrive else drive[2]
			info.append(
				# Translators: Shows drive letter, type of drive (fixed, removable, or network),
				# used capacity and total capacity of a drive
				# (example: C drive, ntfs; 40 GB of 100 GB used (40%).
				_("{driveName} ({driveType} drive): {usedSpace} of {totalSpace} used ({percent}%).").format(
					driveName=drive[0],
					driveType=driveType,
					usedSpace=size(driveInfo[1], memorySizeSystem),
					totalSpace=size(driveInfo[0], memorySizeSystem),
					percent=tryTrunk(driveInfo[3]),
				)
			)
		if scriptHandler.getLastScriptRepeatCount() == 0:
			ui.message(" ".join(info))
		else:
			api.copyToClip(" ".join(info), notify=True)

	def _cancelPendingNetworkSample(self) -> None:
		with self._networkSampleLock:
			if not self._networkSamplePending:
				return
			self._networkSampleToken += 1
			self._networkSamplePending = False
			self._networkCopyRequested = False

	def _deliverNetworkMessage(self, info: str, *, copy: bool) -> None:
		# Deferred callbacks run outside executeScript, so SpeechMode.onDemand would drop output.
		isOnDemand = speech.getState().speechMode == speech.SpeechMode.onDemand
		if isOnDemand:
			speech.setSpeechMode(speech.SpeechMode.talk)
		try:
			if copy:
				api.copyToClip(info, notify=True)
			else:
				ui.message(info)
		finally:
			if isOnDemand:
				speech.setSpeechMode(speech.SpeechMode.onDemand)

	def _finishNetworkSample(
		self,
		token: int,
		startTime: float,
		startCounters: Mapping[str, Any],
	) -> None:
		with self._networkSampleLock:
			if token != self._networkSampleToken:
				return
		try:
			endCounters = getNetworkCounters()
		except (OSError, RuntimeError):
			info = None
		else:
			info = formatNetworkTraffic(startCounters, endCounters, time.monotonic() - startTime)
		with self._networkSampleLock:
			if token != self._networkSampleToken:
				return
			copy = info is not None and self._networkCopyRequested
			self._networkSamplePending = False
			self._networkCopyRequested = False
		if info is None:
			# Translators: Message reported when network traffic cannot be measured.
			info = _("Unable to get network traffic information.")
		self._deliverNetworkMessage(info, copy=copy)

	@scriptHandler.script(
		# Translators: Input help mode message about network traffic rate command in Resource Monitor.
		description=_(
			"Presents receive and send rates for active network interfaces. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_announceNetworkSpeed(self, gesture: inputCore.InputGesture):
		copy = scriptHandler.getLastScriptRepeatCount() > 0
		with self._networkSampleLock:
			if copy and self._networkSamplePending:
				self._networkCopyRequested = True
				return
			self._networkSampleToken += 1
			token = self._networkSampleToken
			self._networkSamplePending = True
			self._networkCopyRequested = copy
		try:
			startCounters = getNetworkCounters()
		except (OSError, RuntimeError):
			with self._networkSampleLock:
				if token != self._networkSampleToken:
					return
				self._networkSamplePending = False
				self._networkCopyRequested = False
			# Translators: Message reported when network traffic cannot be measured.
			ui.message(_("Unable to get network traffic information."))
			return
		if not startCounters:
			with self._networkSampleLock:
				if token != self._networkSampleToken:
					return
				self._networkSamplePending = False
				self._networkCopyRequested = False
			# Translators: Reported when no network interface is connected, excluding local loopback interfaces.
			self._deliverNetworkMessage(_("No connected network interfaces."), copy=copy)
			return
		startTime = time.monotonic()
		core.callLater(
			_NETWORK_SAMPLE_INTERVAL_MS,
			self._finishNetworkSample,
			token,
			startTime,
			startCounters,
		)

	def _getWlanInfo(self) -> str:
		if not self._client_handle:
			return _("No wireless devices")
		errorMessage = _("Unable to get wireless information")

		wlan_ifaces = POINTER(wlanapi.WLAN_INTERFACE_INFO_LIST)()
		try:
			try:
				wlanapi.WlanEnumInterfaces(self._client_handle, None, byref(wlan_ifaces))
			except OSError:
				return errorMessage

			if wlan_ifaces.contents.NumberOfItems == 0:
				return _("No wireless devices")

			info = _("No wireless connections")
			for i in customResize(wlan_ifaces.contents.InterfaceInfo, wlan_ifaces.contents.NumberOfItems):
				if i.isState != wlanapi.wlan_interface_state_connected:
					continue

				wlan_available_network_list = POINTER(wlanapi.WLAN_AVAILABLE_NETWORK_LIST)()
				try:
					wlanapi.WlanGetAvailableNetworkList(
						self._client_handle,
						byref(i.InterfaceGuid),
						0,
						None,
						byref(wlan_available_network_list),
					)
				except OSError:
					return errorMessage

				try:
					for n in customResize(
						wlan_available_network_list.contents.Network,
						wlan_available_network_list.contents.NumberOfItems,
					):
						if n.Flags & wlanapi.WLAN_AVAILABLE_NETWORK_CONNECTED:
							info = _("Connected to {}, signal strength: {}%, security type: {}").format(
								_decodeSSID(n.dot11Ssid),
								n.wlanSignalQuality,
								SECURITY_TYPE.get(n.dot11DefaultAuthAlgorithm),
							)
							break
				finally:
					if wlan_available_network_list:
						wlanapi.WlanFreeMemory(wlan_available_network_list)
			return info
		finally:
			if wlan_ifaces:
				wlanapi.WlanFreeMemory(wlan_ifaces)

	@scriptHandler.script(
		# Translators: Input help mode message about obtaining the ssid of the wireless network,
		# and the strength of the network.
		description=_(
			"Announces the system's wireless network name (SSID), connection strength, and security  protocol. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_wlanStatusReport(self, gesture: inputCore.InputGesture):
		info = self._getWlanInfo()
		if scriptHandler.getLastScriptRepeatCount() == 0:
			ui.message(info)
		else:
			api.copyToClip(info, notify=True)

	@scriptHandler.script(
		# Translators: Input help mode message about Windows version command in Resource Monitor.
		description=_(
			"Announces the operating system (Windows) version in use. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_announceOSVer(self, gesture: inputCore.InputGesture):
		# Unlike other resource usage information, current OS (Windows) version info is static.
		info = getWinVer()
		if scriptHandler.getLastScriptRepeatCount() == 0:
			ui.message(info)
		else:
			api.copyToClip(info, notify=True)

	def getUptime(self) -> str:
		bootTimestamp = psutil.boot_time()
		if bootTimestamp == 0.0:
			raise TypeError
		# tz (timezone) argument is not required for fromtimestamp method (use local time).
		uptime = datetime.now() - datetime.fromtimestamp(bootTimestamp)
		hours, remainingMinutes = divmod(uptime.seconds, 3600)
		minutes, seconds = divmod(remainingMinutes, 60)
		uptimeComponents = []
		uptimeComponents.append(
			# Translators: system uptime in days.
			ngettext("{days:d} day", "{days:d} days", uptime.days).format(days=uptime.days)
		)
		uptimeComponents.append(
			# Translators: system uptime in hours.
			ngettext("{hours:d} hour", "{hours:d} hours", hours).format(hours=hours)
		)
		uptimeComponents.append(
			# Translators: system uptime in minutes.
			ngettext("{minutes:d} minute", "{minutes:d} minutes", minutes).format(minutes=minutes)
		)
		uptimeComponents.append(
			# Translators: system uptime in seconds.
			ngettext("{seconds:d} second", "{seconds:d} seconds", seconds).format(seconds=seconds)
		)
		return ", ".join(uptimeComponents)

	@scriptHandler.script(
		# Translators: Input help mode message about obtaining the system's uptime
		description=_(
			"Announces the system's uptime. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	def script_announceUptime(self, gesture: inputCore.InputGesture):
		try:
			uptime = self.getUptime()
			if scriptHandler.getLastScriptRepeatCount() == 0:
				ui.message(uptime)
			else:
				api.copyToClip(uptime, notify=True)
		except TypeError:
			# Translators: Obtaining uptime failed
			ui.message(_("Failed to get the system's uptime."))

	def _reportGpuInfoInBackground(self, getInfo: Callable[[], str], failureMessage: str) -> None:
		# GPU collection runs nvidia-smi and samples performance counters, which can take a while,
		# so it runs on a background thread to keep NVDA responsive. The result is spoken
		# (or copied if the command was pressed twice) from NVDA's main thread.
		copyToClipboard = scriptHandler.getLastScriptRepeatCount() > 0

		def collect():
			# Catch any exception from the GPU providers.
			try:
				info = getInfo()
			except Exception:  # noqa
				queueHandler.queueFunction(queueHandler.eventQueue, self._deliverGpuMessage, failureMessage, copy=False)
				return
			if copyToClipboard:
				queueHandler.queueFunction(queueHandler.eventQueue, _deliverGpuMessage, info, copy=True)
			else:
				queueHandler.queueFunction(queueHandler.eventQueue, self._deliverGpuMessage, info, copy=False)

		threading.Thread(target=collect, name="resourceMonitorGpu", daemon=True).start()

	def _deliverGpuMessage(self, info: str, *, copy: bool) -> None:
		# Deferred callbacks run outside executeScript, so SpeechMode.onDemand would drop output.
		isOnDemand = speech.getState().speechMode == speech.SpeechMode.onDemand
		if isOnDemand:
			speech.setSpeechMode(speech.SpeechMode.talk)
		try:
			if copy:
				api.copyToClip(info, notify=True)
			else:
				ui.message(info)
		finally:
			if isOnDemand:
				speech.setSpeechMode(speech.SpeechMode.onDemand)

	def _getGpuInfo(self) -> str:
		telemetry = collectGpuTelemetry(self._gpuProviders)
		if telemetry is None:
			return _("No GPU information available.")
		if not telemetry:
			return _("Unable to get GPU information.")
		gpuInfoParts = []
		for label, item in zip(getGpuLabels(telemetry), telemetry):
			if item.temperature is None:
				# Some GPU providers cannot report temperature.
				gpuInfoParts.append(
					# Translators: Shows GPU usage when temperature is unavailable (example: Intel GPU: usage 10%.)
					_("{gpuLabel}: usage {usage}%.").format(
						gpuLabel=label,
						usage=item.utilization,
					)
				)
				continue
			gpuInfoParts.append(
				# Translators: Shows GPU usage and temperature (example: NVIDIA GPU: usage 10%, temp 40 degrees Celsius.)
				_("{gpuLabel}: usage {usage}%, temp {temperature}.").format(
					gpuLabel=label,
					usage=item.utilization,
					temperature=formatGpuTemperature(item.temperature),
				)
			)
		return " ".join(gpuInfoParts)

	@scriptHandler.script(
		# Translators: Input help mode message about GPU usage and temperature command.
		description=_(
			"Announces GPU usage and temperature. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	# Do not report GPU info in secure mode
	# (for NVIDIA, GPU info is obtained by parsing output from another program,
	# potentially introducing security issues such as parsing problems).
	@blockAction.when(blockAction.Context.SECURE_MODE)
	def script_announceGpuInfo(self, gesture: inputCore.InputGesture):
		self._reportGpuInfoInBackground(
			self._getGpuInfo,
			# Translators: Message reported when the GPU command fails unexpectedly.
			_("Failed to get GPU information."),
		)

	def _getGpuMemoryInfo(self) -> str:
		# Memory only: skips the utilization sampling delay.
		telemetry = collectGpuTelemetry(self._gpuProviders, includeUtilization=False)
		if telemetry is None:
			return _("No GPU information available.")
		if not telemetry:
			return _("Unable to get GPU memory information.")
		gpuMemoryParts = []
		for label, item in zip(getGpuLabels(telemetry), telemetry):
			memoryInfo = formatGpuMemory(item.memoryUsed, item.memoryTotal)
			if not memoryInfo:
				continue
			gpuMemoryParts.append(
				# Translators: Shows GPU memory usage (example: Intel GPU: 2.00 GB of 8.00 GB used (25%)).
				_("{gpuLabel}: {memoryInfo}.").format(
					gpuLabel=label,
					memoryInfo=memoryInfo,
				)
			)
		if not gpuMemoryParts:
			return _("No GPU data available.")
		return " ".join(gpuMemoryParts)

	@scriptHandler.script(
		# Translators: Input help mode message about GPU memory (VRAM) command.
		description=_(
			"Announces GPU memory usage. "
			"If pressed twice, copies the information to the clipboard."
		),
		speakOnDemand=True,
	)
	# Do not report GPU info in secure mode
	# (for NVIDIA, GPU info is obtained by parsing output from another program,
	# potentially introducing security issues such as parsing problems).
	@blockAction.when(blockAction.Context.SECURE_MODE)
	def script_announceGpuMemoryInfo(self, gesture: inputCore.InputGesture):
		self._reportGpuInfoInBackground(
			self._getGpuMemoryInfo,
			# Translators: Message reported when the GPU memory command fails unexpectedly.
			_("Failed to get GPU memory information."),
		)
