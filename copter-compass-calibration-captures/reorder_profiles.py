"""Check three seeded parameter profiles across the archived CompassReordering reboots."""
import ast
import re
import struct

from suite_readbacks import parameter_reads, test_output


def profile(values, slot):
    suffix = str(slot) if slot > 1 else ""
    names = [f"COMPASS_{group}{suffix}_{axis}" for group in ("OFS", "DIA", "ODI", "MOT") for axis in "XYZ"]
    names += [f"COMPASS_SCALE{suffix}", f"COMPASS_ORIENT{suffix}",
              f"COMPASS_EXTERN{suffix}" if suffix else "COMPASS_EXTERNAL"]
    return tuple(values[name] for name in names)


def verify():
    log = test_output("Copter-rerun1.log.gz", "CompassReordering")
    stages = log.split("Reboot complete")
    seed_line, = re.findall(r"set_parameters: \((\{'COMPASS_OFS_X': [^\n]+\})\)", stages[0])
    seeds = ast.literal_eval(seed_line)
    assert len(seeds) == 45
    # PARAM_VALUE carries these deliberately assigned numbers as binary32.
    seed_values = {key: struct.unpack("<f", struct.pack("<f", value))[0] for key, value in seeds.items()}
    expected_orders = [(97539, 131874, 263178), (131874, 263178, 97539),
                       (97539, 131874, 263178), (263178, 131874, 97539)]
    profiles = {device: profile(seed_values, slot) for slot, device in enumerate(expected_orders[0], 1)}
    for index, expected_order in enumerate(expected_orders):
        before_next_change, _ = stages[index + 1].split("set_parameters: ({'COMPASS_PRIO1_ID':", 1)
        values = parameter_reads(before_next_change)
        if index == 0:
            order = tuple(values[f"COMPASS_PRIO{slot}_ID"] for slot in range(1, 4))
        else:
            # Last confirmed values for the three priority parameters before this reboot.
            prior = stages[index].split("Rebooting SITL", 1)[0]
            confirmed = dict(re.findall(r"Received wanted PARAM_VALUE COMPASS_PRIO([123])_ID=([.\d]+)", prior))
            order = tuple(float(confirmed[str(slot)]) for slot in range(1, 4))
        assert order == expected_order
        for slot, device in enumerate(order, 1):
            assert profile(values, slot) == profiles[device], (index + 1, slot, device)
        print(f"Post-reboot priority order {expected_order}: 45 seeded fields matched.")


if __name__ == "__main__":
    verify()
