# Resource Monitor Add-on Changelog

This page lists the complete changelog for Resource Monitor add-on releases.

## Version 27.01

* NVDA 2026.3.2 or later is required.
* Fully transitioned to Resource Monitor layer commands set. As a result, NVDA+Shift+number row commands are removed (individual resource info commands can be assigned from input gestures dialog).
* Added a layer commands mode to let NVDA announce resource information and then immediately deactivate the layer. Pressing the layer entry command repeatedly will lock the layer mode as in previous add-on releases.
* Added layer entry setting to configure behavior of layer mode locking (default behavior is to lock the layer mode when layer entry command is pressed once).
* Added a new command (layer command, N and an unassigned command) to announce network traffic (bytes sent/received) for connected network interfaces (contributed by cary-rowen).
* Expanded GPU usage and memory reporting support to include Intel, AMD, and Qualcomm GPUs (contributed by hexxbyte).
* GPU temperature is now reported for non-Nvidia GPUs whose drivers report it to Windows (the same reading Task Manager shows).
* GPU usage and memory announcements now name each GPU by its model (for example, AMD Radeon RX 6750 XT) when available.

## Version 26.11

* NVDA 2026.3 or later is required.

## Version 26.10.2

* Added memory and disk size notation setting to configure how NVDA announces RAM and disk usage/size unit (default is alternative (kb/mb/...).
* Improved reliability of add-on settings upgrade process.
* The default value for wi-fi notification setting is now "both" instead of "off".

## Version 26.10

* NVDA 2026.1 (64-bit) or later is required.
* Added an add-on setting to configure wi-fi connect/disconnect notification method (off, message, sound, both message and sound (default)).
* NVDA+Shift+number row commands used to announce individual resource usage information are deprecated and will be removed in a future add-on release.

## Version 26.09.3

* NVDA will announce wireless network status reporting errors in more situations (contributed by cary-rowen).
* NVDA will correctly report wireless connection status with multiple wireless interfaces and SSIDs containing non-ASCII characters (contributed by cary-rowen).

## Version 26.09.2

* Added compatibility with add-on settings registration mechanics in NVDA 2026.3.

## Version 26.09.1

* Introduced Resource Monitor layer commands with overall resource usage command (NVDA+Shift+E) as layer entry command. Layer commands include C (CPU), D (disks), G (GPU)/Shift+G (GPU memory), M (memory/RAM), O (operating system/Windows version), U (system uptime), and W (wi-fi). Press NVDA+Shift+E then Space for overall resource usage information, and Escape to exit the layer. The individual resource usage commands (NVDA+Shift+number row 1 through 7) are kept for limited backward compatibility (contributed by cary-rowen).

## Version 26.08

* Added Resource Monitor category to NVDA settings to configure GPU temperature reporting unit between Celcius and Fahrenheit (contributed by hexxbyte).
* Added an unassigned command to announce GPU (graphics processing unit) memory usage information (contributed by hexxbyte).
* Pressing NVDA+Shift+3 to report disk usage information will include mapped network drives if connected (contributed by hexxbyte).
* Removed battery status reporting feature. Pressing NVDA+Shift+4 will now report wireless connection status. For battery status, use NVDA's own battery status command (NVDA+Shift+B).

## Version 26.07.4

* NVDA 2026.x will no longer log startup error messages on Windows Server systems when wireless capability modules are unavailable.

## Version 26.07.1

* NVDA will no longer log UI Automation handler errors when a console host (conhost.exe) window is briefly shown and then closed when obtaining GPU information (contributed by hexxbyte).

## Version 26.07

* Removed add-on changelog from add-on help (readme) file.
* Changed CPU load and wireless network status announcements to show average CPU load percentage first and made network status reporting less verbose, respectively.
* NVDA will no longer repeat wireless network status announcements when the add-on is reloaded without first restarting NVDA (Control+NVDA+F3).
* NVDA will no longer announce GPU information in secure screens due to how the feature works internally.
* Battery status anouncement command (NVDA+Shift+4) and announcing battery info as part of the overall resource usage information (NVDA+Shift+E) are deprecated and will be removed in a future add-on release (NVDA provides its own battery status command (NVDA+Shift+B)).

## Version 26.06

* Added an unassigned command to announce GPU (graphics processing unit) information (contributed by kevinderome).

## Version 26.05

* NVDA 2025.3.3 or later is required.

## Version 26.01

* NVDA 2025.3.2 or later is required.
* NVDA will announce Windows Server releases using standardized release name instead of dedicated server release name e.g. Windows Server 24H2 instead of Windows Server 2025.
* NVDA will no longer add "0 minutes" to battery status (example: 4 hours instead of 4 hours, 0 minutes).
* NVDA will recognize additional prefixes for larger memory and storage sizes including ronnabyte (1000 to the power of 9) and quettabyte (1000 to the power of 10).

## Version 25.09

* NVDA 2025.2 or later is required.

## Version 25.07

* Made the add-on code more robust with help from Pyright (a Python static type checker).

## Version 25.06

* Improved connection status announcement when connecting to wireless networks (@danstiv).

## Version 25.02

* Restored limited support for Windows 8.1.
* Improved accuracy of used and total memory information announcement (@danstiv).
* NVDA will no longer appear to freeze briefly when performing memory usage command (NVDA+Shift+2/5) the first time after starting NVDA.
* Windows Insider Preview releases are no longer reported as "Windows Insider".

## Version 24.08

* NVDA 2024.2 or later is required. This allows psutil dependency to be removed from the add-on as NVDA includes it.
* Updated psutil dependency to the version included with NVDA 2024.2 (6.0.0).
* Ruff replaces Flake8 as code linter.

## Version 24.05

* NVDA 2024.1 or later is required.
* NVDA will recognize wireless networks with WPA3 authentication methods such as shared authentication of equals (SAE).

## Version 24.04

* Updated psutil dependency to 5.9.8.
* Added support for speech on demand mode so resource information can be announced in this mode.

## Version 23.11

* Downgraded psutil dependency to 5.9.4 due to problems with memory usage announcements.

## Version 23.10

* Updated psutil dependency to 5.9.5.

## Version 23.09

* NVDA will no longer log startup error messages on Windows Server systems when wireless capability modules are unavailable.

## Version 23.06

* Situation where resourceMonitor doesn't work properly due to unavailability of wireless adapters has been fixed.

## Version 23.05.1

wlanReporter NVDA-addon is now part of resourceMonitor!

* The old way of checking for wireless connections has been replaced by the windows API from wlanReporter: https://github.com/kvark128/WlanReporter/ .
	* After speaking SSID name and strength, NVDA will also now tell you the security type of your network.
	* NVDA will now alert you when you connect and disconnect from a wireless network.
	* NVDA will now alert you when wireless connections is turned on or off.

## Version 23.05

* Added the ability to detect and present the state of the connected wireless network.
	* Announces the name of the connected wireless SSID.
	* Announces the strength of the SSID
	* Announce SSID not found if None is detected.

## Version 23.02

* NVDA 2022.4 or later is required.
* Windows 10 21H2 (November 2021 Update/build 19044) or later is required.

## Version 23.01

* NVDA 2022.3 or later is required.
* Windows 10 or later is required as Windows 7, 8, and 8.1 are no longer supported by Microsoft as of January 2023.
* Updated psutil dependency to 5.9.4.
* NVDA will announce actual processor architecture (x86/AMD64/ARM64) as part of Windows version information.
* On single-core systems, NVDA will no longer announce CPU core load as average CPU load is the same as core load.

## Version 22.03

Version 22.03 is the last stable version to support Windows 7 Service Pack 1, 8, and 8.1.

* NVDA 2021.3 or later is required.
* A warning message will be displayed when attempting to install the add-on on Windows 7, 8, and 8.1.
* Updated psutil dependency to 5.9.0.

## Version 22.01

* NVDA 2021.2 or later is required.

## Version 21.10

* NVDA 2021.1 or later is required due to changes to NVDA that affects this add-on.

## Version 21.08

* Minimum Windows release requirement is now tied to NVDA releases.
* Windows builds 20348 and 22000 are recognized as Windows Server 2022 and Windows 11, respectively.
* On Insider Preview builds, Windows release such as "Windows 10" will not be used. Instead NvDA will announce "Windows Insider".
* On 64-bit systems, processor architecture (x64 or ARM64) will be announced as part of Windows version information.

## Version 21.04

* NVDA 2020.4 or later is required.
* Updated psutil dependency to 5.8.0.
* When pressing add-on commands twice to copy resource information to clipboard, NVDA will announce resource summary that is being copied.

## Version 21.01

* Updated psutil dependency to 5.7.3.
* Shortened Windows version message.
* On Windows 8.1, build.revision will be announced as part of Windows version message, similar to Windows 10.

## Version 20.09

* System uptime is now given as days, hours, minutes, seconds.
* Windows Server Insider Preview build 20201 or later is properly recognized as a Server Insider build.

## Version 20.07

* Windows 10 Version 20H2 is properly recognized when obtaining Windows version information (NVDA+Shift+6).
* Simplified Windows 10 version message i.e. Windows 10 YYMM instead of Windows 10verYYMM when pressing NVDA+Shift+6.

## Version 20.06

* Resolved many coding style issues and potential bugs with Flake8.

## Version 20.04

* Updated psutil dependency to 5.7.0.

## Version 20.01

* NVDA 2019.3 or later is required due to extensive use of Python 3.

## Version 19.11

* Improved detection of Windows Insider Preview builds, especially for 20H1 and beyond.

## Version 19.07

* Updated psutil dependency to 5.6.3.
* Internal changes to battery status announcement command.

## Version 18.12

* Internal changes to support future NVDA releases.

## Version 18.10

* Code has been made more compatible with Python 3.
* Updated psutil dependency to 5.4.7.
* When obtaining disk capacity and memory usage, NVDA will no longer give errors if using a computer or a service with more than a petabyte of RAM or disk size.
* Values for memory and disk usage are shown with up to two decimal places (e.g. 4.00 GB instead of 4.0 GB).
* Improved detection of Windows Insider Preview builds.

## Version 18.04

Version 18.04.x is the last release to support Windows releases earlier than 7 SP1.

* Last release to support Windows Server 2003, Vista and Server 2008.
* Better detection of Windows 10 releases and distinguishing between public and Insider Preview builds.

## Version 17.12

* Added support for 64-bit ARM processors on Windows 10.

## Version 17.09

Important: Version 17.09.x is the last version to support Windows XP.

* Last version to run on Windows XP.
* Windows 10 build 16278 and later is recognized as Version 1709. A minor revision for this add-on will be released once Version 1709 stable build is released.

## Version 17.07.1

* Reintroduce support for Windows XP (broken since version 17.02).

## Version 17.05

* Announcement of system uptime (time passed since last boot; NVDA+Shift+7).

## Version 17.02

* Updated psutil dependency to 5.0.1.
* When checking disk usage, NVDA will no longer present an error dialog on some systems where a removable media is not properly recognized (such as when a card isn't inserted into a card reader).)

## Version 16.08

Starting with version 16.08, add-on releases will be shown as year.month.revision.

* Various revisions of Windows 10 are now properly recognized (such as 1607 for build 14393).
* Windows 10 build revisions (after installing cumulative updates) are properly recognized (such as 14393.51).
* If using Insider Preview builds, this fact is recognized.

## Changes for 4.5

* Add-on repository has moved to GitHub (can be found at https://github.com/josephsl/resourcemonitor).
* Windows Server 2016 is properly recognized.

## Changes for 4.0

* Updated psutil dependency to 2.2.1.
* Vastly improved performance when obtaining information on CPU load.
* Added support for recognition of Windows 10.
* In Windows 10, the build number of Windows will also be announced.
* You can use Add-ons Manager to access add-on help.

## Changes for 3.1

* Resource Monitor officially supports Windows 8.1.
* Updated translations.

## Changes for 3.0

* Updated psutil dependency to 1.2.1.
* Announcement of current Windows version, CPU architecture and service pack if any (NVDA+Shift+6).
* Ability to change add-on shortcut keys (NVDA 2013.3 or later).
* Ability to copy individual resource information to clipboard by pressing resource commands two times.

## Changes for 2.4

* New languages: Chinese (simplified), Ukrainian.
* Updated translations.

## Changes for 2.3

* Added Bulgarian translation.

## Changes for 2.2

* Added following translations: Arabic, Aragonese, Croatian, Dutch, Finnish, French, Galician, German, Hungarian, Italian, Japanese, Korean, Nepali, Polish, Portuguese (Brazil), Russian, Slovak, Slovenian, Spanish, Tamil and Turkish.

## Changes for 2.1

* Updated psutil dependency to version 0.6.1.
* Fixed long delay when getting information of drives.
* Code cleanup.

## Changes for 2.0

* added translation support and translation comments.

## Changes for 1.0

* Initial Release
