# Survey area and point counts on nonempty inputs

Mission Planner 1.3.83 returned **0 m²** for a line between two distinct synthetic points. Its grid generator returned **20 points** for that same input. A rectangle returned **31,755.3513 m²** and **40 points**. Repeating the first vertex at the end of either list left the area and generated count unchanged. These are point counts from local geometry computations. No mission was built or transferred. [Scalar observations and assembly hashes](observations.json)

| Input | Vertices before area call | Vertices after | Area in m² | Grid points before / after |
| --- | ---: | ---: | ---: | ---: |
| Line | 2 | 2 | 0 | 20 / 20 |
| Line with repeated endpoint | 3 | 2 | 0 | 20 / 20 |
| Rectangle | 4 | 4 | 31,755.3513 | 40 / 40 |
| Rectangle with repeated endpoint | 5 | 4 | 31,755.3513 | 40 / 40 |

All four area calls invalidated a list enumerator created immediately beforehand. On each open input the call preserved the original objects in their original order. On an already-closed input, it permanently removed the final repeated reference to the first vertex. A second area call reproduced the same area and retained the new count. The pinned method conditionally appends the first vertex before projection, then removes the final vertex whenever it equals the first. The preview handler calls the generator before calculating the area text and tests the generated list's count. A zero area alone therefore does not suppress point generation for this line fixture. [Area method](../mission-planner-1.3.83-source/Grid/GridUI.cs#L966) · [Preview handler](../mission-planner-1.3.83-source/Grid/GridUI.cs#L609) · [Earlier two-point library result](../coverage/golden/grid-edge-cases.csv)

The probe ran the stock private method on a constructor-free instance of `MissionPlanner.Grid.GridUI` from the portable executable. It called the public `MissionPlanner.Utilities.Grid.CreateGrid` on separate copies of each vertex list before and after the area call. The two open shapes use synthetic east/north offsets about a nominal origin. The rectangle's offsets are approximately 200 by 160 metres; the method reports its projected area. Inputs were nonempty and valid coordinates throughout. This measurement covers the nonempty computation path. It does not cover interactive drawing, an empty-list warning, map tiles, mission acceptance or aircraft behavior.

Run `python -B copter-survey-area-validation/replay.py` from the repository to check the retained rows, known earlier two-point result and release assemblies. On Windows with .NET Framework, add `--replay` to rebuild the temporary probe, execute the four cases, and compare its output with the record. [Verifier](replay.py) · [Release-method probe](AreaProbe.cs)
