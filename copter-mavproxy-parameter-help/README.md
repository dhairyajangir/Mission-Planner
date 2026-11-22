# Copter parameter documentation in MAVProxy

The pinned ArduPilot generator produced a Copter XML file that MAVProxy indexed under 5,799 distinct names. Reading `OSD_TYPE` returned the heading `OSD_TYPE: OSD type`. That key also appears in the archived multicopter parameter list with value zero. The help reader obtained its text from the XML. It read no vehicle parameters during the test. [Generator](../ardupilot-source/ardupilot-master/Tools/autotest/param_metadata/param_parse.py) · [MAVProxy reader](../ardupilot-mavproxy-source/MAVProxy/modules/lib/param_help.py) · [Captured parameters](../sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv)

| Local XML | Reader | Observed result |
| --- | --- | --- |
| Present | Fresh | Printed the selected file path and parameter help |
| Removed after the first lookup | Same reader | Printed the identical help body from its cache |
| Still absent | Second, fresh reader | Reported the missing path and produced no help heading |
| Restored at the same path | Same second reader | Printed the full original output, including the file path |

The source keys the in-memory tree by the XML path and vehicle name. Once that pair is cached, the reader returns the tree before testing file existence. A failed fresh lookup leaves its cache empty, allowing the next call to read the restored file. The test called the original Python helper used by the MAVProxy `param help` command. The complete MAVProxy console and Mission Planner's native Onboard OSD editor are outside this comparison. [Command dispatch](../ardupilot-mavproxy-source/MAVProxy/modules/mavproxy_param.py#L836) · [Recorded observations](observations.json)

The verifier reconciles all 86 distinct repository names in the archived organization API response with the inventory table. The two projects exercised here are ArduPilot at `72b23820` and MAVProxy at `8258c223`. The 5,799 entries count generated documentation names, which includes configurations beyond the attached quadrotor's parameter set. This result adds evidence for one interaction between the two repositories. [Organization inventory](../ArduPilot-Organization-Inventory.md) · [MAVProxy source manifest](../mission-planner-binary-evidence/mavproxy-source-inventory.json)

Run `python -B copter-mavproxy-parameter-help/verify.py` from the archive root with lxml installed. It generates the XML in a temporary directory, checks each reader's output and compares the result to the saved observation. [Verifier](verify.py)
