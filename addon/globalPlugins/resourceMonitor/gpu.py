# Resource Monitor for NVDA
# Presents GPU information
# Copyright 2026 Kevin Derome, Joseph Lee, released under GPL

from typing import override
import os
import os.path
import shutil
import re
import subprocess
import threading
import time
import ctypes
from ctypes import wintypes
from dataclasses import dataclass


@dataclass
class GpuTelemetry:
	utilization: str
	# None when the temperature cannot be read (for example, a driver that does not report it).
	temperature: str | None
	memoryUsed: str
	memoryTotal: str
	# PCI vendor ID, used to avoid listing one GPU through two providers.
	vendorId: int = 0
	# The GPU's model (for example "AMD Radeon RX 6750 XT"), or empty if unknown.
	name: str = ""


# Prevents a conhost.exe console window from flashing on screen when running
# nvidia-smi/where.exe, and avoids NVDA's UIAHandler logging errors while it
# tries (and fails) to probe a console window that closes almost immediately.
_CREATE_NO_WINDOW = 0x08000000


_NVIDIA_VENDOR_ID = 0x10DE

# PCI vendor IDs (as reported by DXGI) of common GPU vendors.
_VENDOR_NAMES = {
	_NVIDIA_VENDOR_ID: "NVIDIA",
	0x1002: "AMD",
	0x1022: "AMD",
	0x8086: "Intel",
	0x5143: "Qualcomm",
	# Snapdragon X GPUs report the ACPI vendor ID "QCOM".
	0x4D4F4351: "Qualcomm",
}


def getVendorName(vendorId: int) -> str | None:
	"""Returns the GPU vendor's name, or None if the vendor is unknown."""
	return _VENDOR_NAMES.get(vendorId)


class BaseGpuProvider:
	def collect(
		self, excludeVendors: frozenset[int], includeUtilization: bool = True
	) -> list[GpuTelemetry] | None:
		"""Returns telemetry, or None if unavailable.

		Providers may skip GPUs (and the work to read them) whose vendor ID is in excludeVendors.
		When includeUtilization is False, only memory is needed and providers may skip
		reading utilization (reported as "0").
		"""
		raise NotImplementedError


class NvidiaGpuProvider(BaseGpuProvider):
	def __init__(self):
		super().__init__()
		self._nvidiaSmiPath = None
		self._nvidiaSmiPathResolved = False

	def _findNvidiaSmiPath(self) -> str | None:
		candidates = []
		for commandName in ("nvidia-smi", "nvidia-smi.exe"):
			found = shutil.which(commandName)
			if found:
				candidates.append(found)
		try:
			whereResult = subprocess.run(
				["where.exe", "nvidia-smi"],
				capture_output=True,
				text=True,
				timeout=2,
				check=False,
				creationflags=_CREATE_NO_WINDOW,
			)
			for line in whereResult.stdout.splitlines():
				path = line.strip().strip('"')
				if path:
					candidates.append(path)
		except (OSError, subprocess.TimeoutExpired):
			pass
		windowsDir = os.environ.get("WINDIR", r"C:\Windows")
		candidates.append(os.path.join(windowsDir, "System32", "nvidia-smi.exe"))
		candidates.append(os.path.join(windowsDir, "Sysnative", "nvidia-smi.exe"))
		for envVar in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
			basePath = os.environ.get(envVar)
			if not basePath:
				continue
			candidates.append(
				os.path.join(basePath, "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe")
			)
		seen = set()
		for path in candidates:
			normalizedPath = os.path.normcase(os.path.abspath(path))
			if normalizedPath in seen:
				continue
			seen.add(normalizedPath)
			if os.path.isfile(path):
				return path
		return None

	@override
	def collect(
		self, excludeVendors: frozenset[int], includeUtilization: bool = True
	) -> list[GpuTelemetry] | None:
		if _NVIDIA_VENDOR_ID in excludeVendors:
			return []
		if not self._nvidiaSmiPathResolved:
			self._nvidiaSmiPath = self._findNvidiaSmiPath()
			self._nvidiaSmiPathResolved = True
		if not self._nvidiaSmiPath:
			return None
		try:
			result = subprocess.run(
				[
					self._nvidiaSmiPath,
					"--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total,name",
					"--format=csv,noheader,nounits",
				],
				capture_output=True,
				text=True,
				timeout=5,
				check=True,
				creationflags=_CREATE_NO_WINDOW,
			)
		except (subprocess.CalledProcessError, OSError, subprocess.TimeoutExpired):
			return []
		lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
		if not lines:
			return []
		items: list[GpuTelemetry] = []
		for line in lines:
			gpuData = [part.strip() for part in line.split(",")]
			if len(gpuData) < 4:
				continue
			items.append(
				GpuTelemetry(
					utilization=gpuData[0],
					temperature=gpuData[1],
					# nvidia-smi reports memory.used/memory.total in MiB when "nounits" is requested.
					memoryUsed=gpuData[2],
					memoryTotal=gpuData[3],
					vendorId=_NVIDIA_VENDOR_ID,
					# The name is queried last, so rejoin it in case it contains a comma.
					name=",".join(gpuData[4:]).strip(),
				)
			)
		return items


# Generic provider for any WDDM 2.0+ GPU (Intel, AMD, Qualcomm, integrated or discrete).
# Utilization and memory in use come from Windows performance counters (PDH),
# total memory and the model name come from DXGI, and temperature comes from the adapter
# performance data D3DKMT exposes since WDDM 2.4/Windows 10 1803 (the same reading Task Manager shows).

_PDH_FMT_DOUBLE = 0x00000200
_PDH_MORE_DATA = 0x800007D2
_PDH_CSTATUS_VALID_DATA = 0
_PDH_CSTATUS_NEW_DATA = 1
_DXGI_ADAPTER_FLAG_SOFTWARE = 2
_KMTQAITYPE_ADAPTERPERFDATA = 62
# Adapters with less dedicated memory than this (typically integrated GPUs) are reported
# against shared system memory instead.
_MIN_DEDICATED_BYTES = 512 * 1024 * 1024
# Utilization counters are rates, so two samples this far apart are needed.
_SAMPLE_INTERVAL = 0.2

_luidPattern = re.compile(r"luid_0x([0-9a-fA-F]+)_0x([0-9a-fA-F]+)")
_enginePattern = re.compile(r"luid_0x([0-9a-fA-F]+)_0x([0-9a-fA-F]+)_phys_(\d+)_eng_(\d+)_engtype_(.+)$")


class _PdhCounterValue(ctypes.Structure):
	_fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class _PdhCounterValueItem(ctypes.Structure):
	_fields_ = [("szName", wintypes.LPWSTR), ("FmtValue", _PdhCounterValue)]


class _DxgiAdapterDesc1(ctypes.Structure):
	_fields_ = [
		("Description", ctypes.c_wchar * 128),
		("VendorId", wintypes.UINT),
		("DeviceId", wintypes.UINT),
		("SubSysId", wintypes.UINT),
		("Revision", wintypes.UINT),
		("DedicatedVideoMemory", ctypes.c_size_t),
		("DedicatedSystemMemory", ctypes.c_size_t),
		("SharedSystemMemory", ctypes.c_size_t),
		("LuidLow", wintypes.DWORD),
		("LuidHigh", wintypes.LONG),
		("Flags", wintypes.UINT),
	]


class _D3dkmtOpenAdapterFromLuid(ctypes.Structure):
	_fields_ = [
		("LuidLow", wintypes.DWORD),
		("LuidHigh", wintypes.LONG),
		("hAdapter", wintypes.UINT),
	]


class _D3dkmtCloseAdapter(ctypes.Structure):
	_fields_ = [("hAdapter", wintypes.UINT)]


class _D3dkmtQueryAdapterInfo(ctypes.Structure):
	_fields_ = [
		("hAdapter", wintypes.UINT),
		("Type", ctypes.c_int),
		("pPrivateDriverData", ctypes.c_void_p),
		("PrivateDriverDataSize", wintypes.UINT),
	]


class _D3dkmtAdapterPerfData(ctypes.Structure):
	_fields_ = [
		("PhysicalAdapterIndex", ctypes.c_uint32),
		("MemoryFrequency", ctypes.c_uint64),
		("MaxMemoryFrequency", ctypes.c_uint64),
		("MaxMemoryFrequencyOC", ctypes.c_uint64),
		("MemoryBandwidth", ctypes.c_uint64),
		("PCIEBandwidth", ctypes.c_uint64),
		("FanRPM", wintypes.ULONG),
		# Tenths of a percent.
		("Power", wintypes.ULONG),
		# Tenths of a degree Celsius.
		("Temperature", wintypes.ULONG),
		("PowerStateOverride", ctypes.c_ubyte),
	]


@dataclass
class _AdapterInfo:
	luid: tuple[int, int]
	vendorId: int
	dedicatedBytes: int
	sharedBytes: int
	name: str = ""


def _vtableCall(obj: ctypes.c_void_p, index: int, argTypes: tuple[type, ...], *args: object) -> int:
	vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
	function = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argTypes)(vtable[index])
	return function(obj, *args)


def _enumerateDxgiAdapters() -> list[_AdapterInfo]:
	adapters: list[_AdapterInfo] = []
	try:
		dxgi = ctypes.WinDLL("dxgi")
		iid = (ctypes.c_byte * 16)()
		ctypes.oledll.ole32.IIDFromString("{770aae78-f26f-4dba-a829-253c83d1b387}", iid)
		factory = ctypes.c_void_p()
		if dxgi.CreateDXGIFactory1(ctypes.byref(iid), ctypes.byref(factory)) != 0:
			return adapters
	except (OSError, AttributeError):
		return adapters
	try:
		index = 0
		while True:
			adapter = ctypes.c_void_p()
			# IDXGIFactory1::EnumAdapters1 is vtable slot 12.
			if _vtableCall(
				factory, 12, (wintypes.UINT, ctypes.POINTER(ctypes.c_void_p)), index, ctypes.byref(adapter)
			) != 0:
				break
			index += 1
			try:
				desc = _DxgiAdapterDesc1()
				# IDXGIAdapter1::GetDesc1 is vtable slot 10.
				if _vtableCall(adapter, 10, (ctypes.POINTER(_DxgiAdapterDesc1),), ctypes.byref(desc)) != 0:
					continue
				if desc.Flags & _DXGI_ADAPTER_FLAG_SOFTWARE:
					continue
				adapters.append(
					_AdapterInfo(
						luid=(desc.LuidHigh & 0xFFFFFFFF, desc.LuidLow),
						vendorId=desc.VendorId,
						dedicatedBytes=desc.DedicatedVideoMemory,
						sharedBytes=desc.SharedSystemMemory,
						name=desc.Description.strip(),
					)
				)
			finally:
				_ = _vtableCall(adapter, 2, ())  # IUnknown::Release
	finally:
		_ = _vtableCall(factory, 2, ())
	return adapters


def _readTemperature(luid: tuple[int, int]) -> str | None:
	"""Returns the adapter's temperature in degrees Celsius as text, or None if it is not reported."""
	try:
		gdi32 = ctypes.windll.gdi32
		openAdapter = _D3dkmtOpenAdapterFromLuid(luid[1], ctypes.c_long(luid[0]).value, 0)
		if gdi32.D3DKMTOpenAdapterFromLuid(ctypes.byref(openAdapter)) != 0:
			return None
	except (OSError, AttributeError):
		return None
	perfData = _D3dkmtAdapterPerfData()
	query = _D3dkmtQueryAdapterInfo(
		openAdapter.hAdapter,
		_KMTQAITYPE_ADAPTERPERFDATA,
		ctypes.addressof(perfData),
		ctypes.sizeof(perfData),
	)
	try:
		if gdi32.D3DKMTQueryAdapterInfo(ctypes.byref(query)) != 0:
			return None
	finally:
		_ = gdi32.D3DKMTCloseAdapter(ctypes.byref(_D3dkmtCloseAdapter(openAdapter.hAdapter)))
	# Drivers that do not report temperature (common for integrated GPUs) leave it at zero.
	if not perfData.Temperature:
		return None
	return str(round(perfData.Temperature / 10.0, 1))


class WddmGpuProvider(BaseGpuProvider):
	@staticmethod
	def _readCounter(counter: ctypes.c_void_p) -> list[tuple[str, float]]:
		pdh = ctypes.windll.pdh
		bufferSize = wintypes.DWORD(0)
		itemCount = wintypes.DWORD(0)
		status = pdh.PdhGetFormattedCounterArrayW(
			counter, _PDH_FMT_DOUBLE, ctypes.byref(bufferSize), ctypes.byref(itemCount), None
		)
		if (status & 0xFFFFFFFF) != _PDH_MORE_DATA:
			return []
		buffer = ctypes.create_string_buffer(bufferSize.value)
		status = pdh.PdhGetFormattedCounterArrayW(
			counter, _PDH_FMT_DOUBLE, ctypes.byref(bufferSize), ctypes.byref(itemCount), buffer
		)
		if status != 0:
			return []
		items = ctypes.cast(buffer, ctypes.POINTER(_PdhCounterValueItem))
		values = []
		for i in range(itemCount.value):
			item = items[i]
			if item.FmtValue.CStatus in (_PDH_CSTATUS_VALID_DATA, _PDH_CSTATUS_NEW_DATA):
				values.append((item.szName, item.FmtValue.doubleValue))
		return values

	def _sample(
		self, includeUtilization: bool
	) -> tuple[list[tuple[str, float]], list[tuple[str, float]], list[tuple[str, float]]] | None:
		"""Returns (engine, dedicated usage, shared usage) counter values, or None if unsupported.

		Utilization is a rate, so reading it needs two samples taken _SAMPLE_INTERVAL apart.
		Memory counters are instantaneous and need only one, so without utilization there is no wait
		(engine values are then empty).
		"""
		pdh = ctypes.windll.pdh
		query = ctypes.c_void_p()
		if pdh.PdhOpenQueryW(None, 0, ctypes.byref(query)) != 0:
			return None
		try:
			paths = [
				r"\GPU Adapter Memory(*)\Dedicated Usage",
				r"\GPU Adapter Memory(*)\Shared Usage",
			]
			if includeUtilization:
				paths.append(r"\GPU Engine(*)\Utilization Percentage")
			counters = []
			for path in paths:
				counter = ctypes.c_void_p()
				if pdh.PdhAddEnglishCounterW(query, path, 0, ctypes.byref(counter)) != 0:
					return None
				counters.append(counter)
			if includeUtilization:
				pdh.PdhCollectQueryData(query)
				time.sleep(_SAMPLE_INTERVAL)
			if pdh.PdhCollectQueryData(query) != 0:
				return None
			return (
				self._readCounter(counters[2]) if includeUtilization else [],
				self._readCounter(counters[0]),
				self._readCounter(counters[1]),
			)
		finally:
			pdh.PdhCloseQuery(query)

	@staticmethod
	def _luidOf(instanceName: str) -> tuple[int, int] | None:
		match = _luidPattern.search(instanceName)
		if not match:
			return None
		return (int(match.group(1), 16), int(match.group(2), 16))

	@override
	def collect(
		self, excludeVendors: frozenset[int], includeUtilization: bool = True
	) -> list[GpuTelemetry] | None:
		# Enumerated on every call (it is cheap): adapter LUIDs change after a driver update or reset,
		# or when an external GPU is connected, and a failed enumeration should not stick.
		allAdapters = _enumerateDxgiAdapters()
		if allAdapters and all(a.vendorId in excludeVendors for a in allAdapters):
			# Everything here is already reported by another provider; skip the sampling.
			return []
		try:
			sample = self._sample(includeUtilization)
		except (OSError, AttributeError):
			return None
		if sample is None:
			return None
		engineValues, dedicatedValues, sharedValues = sample
		# Sum usage of every process on the same engine, then report the busiest engine
		# (this is what Task Manager shows for an adapter).
		engineTotals: dict[tuple[int, int], dict[tuple[str, str], float]] = {}
		for name, value in engineValues:
			match = _enginePattern.search(name)
			if not match:
				continue
			luid = (int(match.group(1), 16), int(match.group(2), 16))
			engineKey = (match.group(3) + "_" + match.group(4), match.group(5))
			engines = engineTotals.setdefault(luid, {})
			engines[engineKey] = engines.get(engineKey, 0.0) + value
		dedicatedUsage: dict[tuple[int, int], float] = {}
		for name, value in dedicatedValues:
			luid = self._luidOf(name)
			if luid:
				dedicatedUsage[luid] = value
		sharedUsage: dict[tuple[int, int], float] = {}
		for name, value in sharedValues:
			luid = self._luidOf(name)
			if luid:
				sharedUsage[luid] = value
		adapters = [a for a in allAdapters if a.vendorId not in excludeVendors]
		if not allAdapters:
			# DXGI unavailable: report utilization only, memory total is unknown.
			adapters = [_AdapterInfo(luid, 0, 0, 0) for luid in engineTotals]
		mib = 1024.0 * 1024.0
		items: list[GpuTelemetry] = []
		for adapter in adapters:
			engines = engineTotals.get(adapter.luid)
			if engines is None and adapter.luid not in dedicatedUsage:
				# Windows reports nothing for this adapter (for example, a powered-off discrete GPU).
				continue
			utilization = min(100.0, max(engines.values())) if engines else 0.0
			if adapter.dedicatedBytes >= _MIN_DEDICATED_BYTES:
				usedBytes = dedicatedUsage.get(adapter.luid, 0.0)
				totalBytes = adapter.dedicatedBytes
			else:
				usedBytes = sharedUsage.get(adapter.luid, 0.0) + dedicatedUsage.get(adapter.luid, 0.0)
				totalBytes = adapter.sharedBytes + adapter.dedicatedBytes
			items.append(
				GpuTelemetry(
					utilization=str(round(utilization)),
					# Temperature is only announced with utilization; the memory command skips reading it.
					temperature=_readTemperature(adapter.luid) if includeUtilization else None,
					memoryUsed=str(round(usedBytes / mib)),
					memoryTotal=str(round(totalBytes / mib)),
					vendorId=adapter.vendorId,
					name=adapter.name,
				)
			)
		return items


# Serializes collection when GPU commands run on background threads in quick succession.
_collectLock = threading.Lock()


def collectGpuTelemetry(
	providers: list[BaseGpuProvider], includeUtilization: bool = True
) -> list[GpuTelemetry] | None:
	"""Collects GPUs from every provider.

	Can be slow (it runs nvidia-smi and samples performance counters), so call it off NVDA's main thread.
	Set includeUtilization to False when only memory is needed, which avoids the utilization sampling delay.

	Returns None if no provider is available, an empty list if providers are available
	but none returned data, otherwise all GPUs found. A vendor already reported by an earlier
	provider is skipped by later ones, so NVIDIA GPUs come from nvidia-smi (with temperature)
	and the others from the generic provider.
	"""
	with _collectLock:
		hasProvider = False
		items: list[GpuTelemetry] = []
		claimedVendors: set[int] = set()
		for provider in list(providers):
			telemetry = provider.collect(frozenset(claimedVendors), includeUtilization)
			if telemetry is None:
				continue
			hasProvider = True
			items.extend(item for item in telemetry if item.vendorId not in claimedVendors)
			claimedVendors.update(item.vendorId for item in telemetry if item.vendorId)
		if not hasProvider:
			return None
		return items


def getGpuProviders() -> list[BaseGpuProvider]:
	# Order matters: a vendor already reported by an earlier provider is skipped in later ones.
	# NVIDIA first (it also reports temperature), then the generic provider for everything else.
	return [NvidiaGpuProvider(), WddmGpuProvider()]
