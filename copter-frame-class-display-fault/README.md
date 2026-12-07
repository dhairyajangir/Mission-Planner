# Modern frame-class page with an incomplete parameter cache

The released Mission Planner 1.3.83 Windows component `ConfigFrameClassType` disables its entire page if either `FRAME_CLASS` or `FRAME_TYPE` is absent from the local cache. All 15 radio controls remained visible in each offscreen render. [Source gate](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigFrameClassType.cs#L36) · [Recorded control states and image hashes](results.json)

| Page instance | Class / type in cache | Checked | Enabled radios |
| --- | --- | --- | ---: |
| [Fresh baseline](baseline.png) | 1 / 0 | Quad and Plus | 14 |
| [Fresh, missing class](missing_class.png) | absent / 0 | Other | 0 |
| [Same instance after restoring class](restored_same_instance.png) | 1 / 0 | Quad and Plus | 0 |
| [Fresh, missing type](missing_type.png) | 1 / absent | Other | 0 |
| [Fresh after restoring both keys](restored_fresh.png) | 1 / 0 | Quad and Plus | 14 |

Both missing-input images are byte-identical. The fresh restored image matches the original baseline byte for byte. Reactivating the previously disabled instance updated the checked controls while the entire page remained disabled. In the component source, the missing-key branch sets `Enabled = false` and returns. Its complete-cache branch applies the class and type selections. [Activation](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigFrameClassType.cs#L36)

The fixture instantiated the shipped control from the pinned portable ZIP in a temporary Windows .NET Framework process, populated a local ArduCopter2 cache and rendered with `DrawToBitmap`. The transport was closed before every activation. Activation calls the component's own parameter setter with the cached values; the release returns early when a value already matches. The observer counted zero outgoing packet events across all five captures. No radio buttons were clicked. The earlier stock Linux/Mono connected capture covers the normal Quad/Plus page. This comparison supplies the missing-input evidence for `ledger:setup-page-frame-class` at component scope. [Fixture](FrameClassDisplay.cs) · [Parameter comparison](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/Mavlink/MAVLinkInterface.cs#L1646) · [Earlier stock page](../gui-original-mono-evidence-20261122/connected/frame-type.png)

Run `python -B copter-frame-class-display-fault/verify.py` to verify the retained images, recorded states and archive identity. On Windows, `python -B copter-frame-class-display-fault/run.py` repeats the comparison from the portable ZIP. [Verifier](verify.py) · [Runner](run.py)
