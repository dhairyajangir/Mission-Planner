# Missing layout entries on Hexa/Plus and Octa/Plus

Deleting the Hexa/Plus entry from the local layout table removed all six motor-number and rotation labels from the stock Hexa page. The Octa page rendered exactly as before. Deleting only the Octa/Plus entry produced the reverse result and removed eight labels. Restoring the archived file reproduced both original renders and control trees. [Run record](results.json) · [Hexa baseline](baseline-hexa.png) · [Hexa with its entry omitted](without_hexa-hexa.png) · [Octa baseline](baseline-octa.png) · [Octa with its entry omitted](without_octa-octa.png)

| Local layout | Hexa/Plus displayed rows | Octa/Plus displayed rows |
| --- | ---: | ---: |
| Release file | 6 | 8 |
| Hexa/Plus omitted | 0 | 8 |
| Octa/Plus omitted | 6 | 0 |
| Release file restored | 6 | 8 |

Each affected row's text rectangle became uniform background. All pixels outside those rectangles matched the frame's baseline. The component kept the class and type captions, and its tree retained six or eight enabled, visible individual motor button controls, respectively. The offscreen WinForms render drew the motor labels, but omitted the custom button captions even in the baseline. The button counts come from the actual controls. [Hexa tree with missing entry](without_hexa-hexa.tsv) · [Octa tree with missing entry](without_octa-octa.tsv)

## Comparison with the archived frames

In the earlier connected page probe, Hexa/Plus reported FRAME_CLASS=2 and FRAME_TYPE=0. Octa/Plus reported 3 and 0. The six and eight labels in the present healthy runs match the complete ordered text of those earlier records. A separate Windows research-copy GUI capture supplies the same labels and button counts for both configurations. The original, unmodified full-app screenshot previously verified for Quad/Plus concerns a different frame. [Hexa page record](../sitl-evidence/motor-layout-page/layout-hexa.txt) · [Octa page record](../sitl-evidence/motor-layout-page/layout-octa.txt) · [Research-copy GUI summary](../sitl-evidence/live-gui-vehicles/vehicles-summary.csv) · [Earlier Quad/Plus audit](../copter-motor-layout-display-audit/README.md)

The pinned page finds a layout by numeric class and type. Its fallback uses the fixture's reported vehicle type to set the button count; label creation requires a matching layout. The two captions use parameter metadata separately. Each fault fixture retains the expected version and every other layout entry. The verifier compares both healthy states for each frame with the original ZIP. [Source lookup](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigMotorTest.cs#L236) · [Fallback count](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigMotorTest.cs#L167) · [Label loop](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigMotorTest.cs#L61)

Each of the eight cases used a fresh Windows process and the unmodified ConfigMotorTest component. The fixture populated a local parameter cache and loaded the release's parameter options into a temporary profile. The stream stayed closed and packet observers counted zero sent and zero received in every case. No simulator, device or button input was used. This fault evidence covers display on these two archived configurations. It does not establish physical rotation, vehicle command handling or a full-application fault display. [Fixture](FrameDisplay.cs) · [Runner](run.py)

Run `python -B copter-cross-frame-layout-display/verify.py` from the repository root to compare the archived frame records, layout table, trees, pixels and packet counts. It requires Pillow. On Windows, `python -B copter-cross-frame-layout-display/run.py` compiles the same fixture and repeats the eight cases against a temporary release extraction. Comparing new image hashes requires a matching rendering environment.
