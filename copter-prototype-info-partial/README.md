# Copter identity with a partial parameter list

The prototype's read-only `info` command returned exit code 0 for both sides of a recorded, deliberately restricted parameter download. With all 1,431 names it printed Copter frame class 1 and type 0. With only the 12 names delivered to the original GUI it still identified Copter, printed `None` for both frame fields and reported 12 parameters. The output contained no incomplete-download warning. [Retained output](observations.json) · [CLI dispatch](../custom-gcs/customgcs/__main__.py) · [Parameter reader](../custom-gcs/customgcs/link.py)

| Input supplied to the original reader | Class | Type | Names returned | Modeled one-second quiet intervals |
| --- | --- | --- | ---: | ---: |
| All simulator replies | 1 | 0 | 1,431 | 0 |
| Replies the archive's filter delivered to Mission Planner | None | None | 12 | 8 |
| Complete stream with only `FRAME_TYPE` replies withheld locally | 1 | None | 1,430 | 8 |

The prototype collects values by name. When the eight-second quiet interval expires it returns the dictionary it has. Its identity reader preserves absent frame fields as `None`. The CLI prints the size of the returned dictionary and exits successfully on the `info` branch. By comparison, the stock Mission Planner capture on the restricted side of the same exchange displayed **Loading** with **12 of 1,431**. Its UI session and the new prototype replay are separate observations. [Identity reader](../custom-gcs/customgcs/vehicle.py) · [Stock GUI capture](../gui-original-copter-param-loading/README.md)

The verifier decodes both retained byte streams, checks their SHA-256 and confirms that the 52 delivered parameter replies occur byte for byte and in order among the 4,401 replies from the simulator. Both streams identify a disarmed quadrotor. Only the third case removes an additional parameter from the complete stream. The test invokes the original CLI, inspection, parameter reader and identity code. An in-memory connection records the read request and supplies the captured replies in order. Its clock advances on empty reads. The figures measure the original reader's stopping rule in the replay. Run `python -B copter-prototype-info-partial/verify.py` from the archive root. [Verifier](verify.py) · [Archive and filter provenance](../gui-original-copter-param-loading/README.md)
