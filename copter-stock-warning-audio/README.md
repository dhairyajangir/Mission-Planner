# A disconnected Mission Planner warning produced speech

Mission Planner 1.3.83 spoke “Offline audio check” through Festival when its local altitude value satisfied an equality rule. The application requested the phrase three times. Festival wrote the same waveform each time. Changing the rule from equal to zero to greater than zero produced no speech request or audio file. Both original application processes stayed up for 20 seconds after the application-load message. [Listen to the stock warning](positive/tts.wav) · [Positive rule](positive/warnings.xml) · [False rule](negative/warnings.xml) · [Positive speech log](positive/release-excerpt.log) · [False-case log](negative/guest.log)

The WAV contains 29,121 mono, 16-bit PCM frames at 16,000 Hz, about 1.82 seconds. It matches every byte of a fresh independent synthesis of the fixed phrase using the same Festival voice. Each output began in an empty directory. Festival's RIFF file was copied by its configured audio command. The guest exposed no sound device. This establishes generated speech under Linux/Mono with the configured file output. Physical playback and intelligibility to a listener were outside the observation. [Independent WAV](reference-matched/tts.wav) · [Positive write hashes](positive/sink.log) · [Festival settings](festivalrc) · [File sink](sink.sh)

## Input and runtime

Both runs loaded a fresh profile with speech enabled, an empty automatic-connection list and the same disabled plugins. The local warning used the persisted warning-file format from an earlier GUI test. It selected the numeric field `alt`, warning type `SpeakAndText`, threshold zero and a seven-second repeat interval. Only the comparator changed. Each process ran the unmodified portable executable in an isolated Xvfb display with a loopback-only network namespace. Neither run used a vehicle, simulator or recorded telemetry. All 1,317 release files matched the archive on exit. Each application extraction also contained two new application log files. [Previous saved rule](../gui-original-offline-warning-rule/focused/warnings-saved.xml) · [Profile](positive/config.xml) · [Archive comparison](positive/archive-comparison.json)

At startup Mission Planner supplies the enabled speech engine to `WarningEngine.Start`. For a matching `SpeakAndText` rule the engine calls `SpeakAsync`. The Mono implementation starts Festival using Bash and sends the text to its `SayText` function. These runs used the signed Ubuntu Noble Festival 2.5.0 package and its English `kal_diphone` voice, extracted in temporary storage. Festival's installed `siteinit.scm` documents the `Audio_Command` method and `riff` format. The prepared guest mounted the genuine executable, voice and libraries read-only and retained the package hashes. [Warning engine](../mission-planner-1.3.83-source/ExtLibs/Utilities/Warnings/WarningEngine.cs) · [Mono speech implementation](../mission-planner-1.3.83-source/Utilities/Speech.cs) · [Ubuntu package hashes](packages.sha256)

## Why the speech log alone was insufficient

In an earlier run, the guest shell found the genuine executable at `/usr/bin/festival`. Mission Planner logged the phrase four times, while its child shell reported `festival: command not found`. The sink received nothing. A separate diagnostic captured the application's child command search path as `/opt/mp/gdal:/opt/mp/gdal/plugins:/usr/lib/x86_64-linux-gnu/pulseaudio`. Restoring the ordinary executable path in that diagnostic child selected the packaged Festival and produced four matching WAV hashes. [Failed lookup](matched-true/release-excerpt.log) · [Failed-case output check](matched-true/guest.log) · [Child path](speech-enabled/child-env.log) · [Diagnostic writes](speech-enabled/sink.log)

The final equality and greater-than runs both included `/usr/bin:/bin` in their inherited `LD_LIBRARY_PATH`, alongside the packaged audio libraries. This allowed the application-launched Bash process to find Festival. Neither final run used the diagnostic Bash startup file. The same unmodified warning code and Festival binary ran in both. The three positive writes and zero negative writes apply to these bounded sessions. [Launcher](run.py) · [Guest observation](guest.sh)

## Timing of repeated speech requests

The positive run logged three speech-child starts at 15:53:55, 15:54:02 and 15:54:09 on 22 November 2026. Both intervals were seven seconds at the log's one-second resolution, matching the rule's repeat setting. The greater-than control logged zero starts in its 20-second observation window. [Positive timestamps](positive/release-excerpt.log) · [Control log](negative/release-excerpt.log) · [Control observation window](negative/guest.log)

The earlier lookup failure and the separate successful diagnostic both recorded intervals of eight, seven and seven seconds with the same saved rule. Only the successful diagnostic wrote audio. The timestamp comes from the Bash child process’s `StartTime`, logged before Mission Planner sends the phrase to Festival. The sink retained hashes without timestamps, so the interval between generated waveforms and the time to audible speech remain unmeasured. [Lookup failure](matched-true/release-excerpt.log) · [Successful diagnostic](speech-enabled/release-excerpt.log) · [Diagnostic writes](speech-enabled/sink.log) · [Speech.cs](../mission-planner-1.3.83-source/Utilities/Speech.cs#L89)

## Verify and replay

Run `python -B copter-stock-warning-audio/verify.py` from the repository root. It checks both application inputs, timing, archive comparisons, waveform samples, reference bytes and sink events.

The replay requires the existing Ubuntu-E isolated Mono GUI base at `/tmp/mission-planner-original-gui-nov21/root`. Run the preparation script in Ubuntu-E to download verified Ubuntu packages into a new temporary directory. Then use the directory it prints as `$packages` and choose a new output directory as `$out`. The three captures run offline.

```sh
bash copter-stock-warning-audio/prepare.sh
python3 -B copter-stock-warning-audio/run.py "$packages" "$out/reference-matched" reference
python3 -B copter-stock-warning-audio/run.py "$packages" "$out/positive" EQ
python3 -B copter-stock-warning-audio/run.py "$packages" "$out/negative" GT
python3 -B copter-stock-warning-audio/verify.py --out "$out"
```
