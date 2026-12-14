import contextlib
import io
import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import convert_uad_minimoog as uad


def pack(value):
    if isinstance(value, str):
        data = value.encode("utf-8")
        if len(data) < 32:
            return bytes([0xa0 + len(data)]) + data
        return b"\xd9" + bytes([len(data)]) + data
    if isinstance(value, list):
        return bytes([0x90 + len(value)]) + b"".join(pack(item) for item in value)
    if isinstance(value, dict):
        return bytes([0x80 + len(value)]) + b"".join(
            pack(key) + pack(item) for key, item in value.items())
    raise TypeError(value)


def chunk(tag, data):
    return tag + struct.pack("<I", len(data)) + data + (b"\0" if len(data) & 1 else b"")


def controls():
    values = {key: 0.0 for key in list(uad.POTS) + list(uad.SWITCHES) + list(uad.TIMES)}
    values.update(tune=0.25, filtcutoff=-2.0, pbrange=1, osc2tune=8.0, osc3tune=-8.0,
                  exton=True, extfbonoff=True, noisepink=True, fenvattack=1.0013)
    for n in (1, 2, 3):
        values["osc{}oct".format(n)] = n
        values["osc{}type".format(n)] = n + 1
    return values


def preset(name="Test Sound", category="Bass", values=None):
    metadata = pack({"bankchain": ["UADx Moog Minimoog Synth"], "name": name,
                     "types": [[category]]})
    payload = json.dumps({"controls": {k: {"real_value": v} for k, v in
                                       (controls() if values is None else values).items()}}).encode() + b"\0"
    state = b"plugin_state_payload[$i#I" + struct.pack(">h", len(payload)) + payload
    # The second slot is inactive and must not override the first one.
    state += b"alternate_state" + b"plugin_state_payload[$i#I\x00\x02{}\0"
    body = b"NIKS" + chunk(b"NISI", b"\x01\0\0\0" + metadata) + chunk(b"PCHK", state)
    return b"RIFF" + struct.pack("<I", len(body)) + body


class UadConverterTests(unittest.TestCase):
    def test_control_mapping_and_envelope(self):
        result = uad.convert(controls())
        self.assertEqual(result["cutoff"], 3)
        self.assertEqual(result["bendRange"], 2)
        self.assertEqual(result["osc2Freq"], 7)
        self.assertEqual(result["osc3Freq"], -7)
        self.assertEqual(result["osc3Wave"], 4)
        self.assertEqual(result["noiseColor"], 1)
        self.assertEqual(result["feedback"], 1)
        self.assertAlmostEqual(result["fAttack"], 10 * math.log(9) / math.log(81), places=4)
        self.assertEqual(uad.contour_position(0), 0)
        self.assertEqual(uad.contour_position(12), 10)

    def test_build_bank_and_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            library = Path(folder) / "library"
            library.mkdir()
            (library / "a.nksf").write_bytes(preset("Zeta", "Bass"))
            (library / "b.nksf").write_bytes(preset("Alpha", "Lead"))
            (library / "bad.nksf").write_bytes(b"bad")
            output = Path(folder) / "export.json"
            with contextlib.redirect_stderr(io.StringIO()) as errors, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(uad.main([str(library), str(output)]), 0)
            self.assertIn("bad.nksf", errors.getvalue())
            bank = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(bank["format"], "MiniMoopBank")
            self.assertEqual([c["name"] for c in bank["categories"]], ["Bass", "Lead"])
            self.assertEqual(bank["categories"][0]["presets"][0]["name"], "Zeta")
            self.assertEqual(bank["categories"][1]["presets"][0]["values"]["osc2Freq"], 7)

    def test_rejects_bad_data_and_empty_bank(self):
        with self.assertRaises(ValueError):
            uad.riff_chunks(preset()[:-1])
        with self.assertRaises(ValueError):
            uad.read_msgpack(b"\x81\xa1a")
        values = controls()
        del values["glide"]
        with self.assertRaises(ValueError):
            uad.convert(values)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "bad.nksf").write_bytes(b"bad")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(uad.main([folder, str(Path(folder) / "out.json")]), 1)
            self.assertFalse((Path(folder) / "out.json").exists())


if __name__ == "__main__":
    unittest.main()
