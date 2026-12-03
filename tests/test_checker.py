import unittest

from game.challenge import BUGGY_CODE, REFERENCE_CODE
from game.checker import check_code


class CheckerTests(unittest.TestCase):
    def test_reference_solution_passes_every_checkpoint(self):
        result = check_code(REFERENCE_CODE)
        self.assertTrue(result["syntax_ok"])
        self.assertEqual(result["repairs"], result["total"])
        self.assertFalse(result["integrity_error"])

    def test_equivalent_reindeer_and_message_implementations_pass(self):
        source = REFERENCE_CODE.replace(
            "return RENNTIERE[:]",
            "return RENNTIERE",
        ).replace(
            'return f"Frohe Weihnachten, {kind}!"',
            'return "Frohe Weihnachten, " + kind + "!"',
        )

        result = check_code(source)

        self.assertEqual(result["repairs"], result["total"])
        self.assertTrue(all(check["passed"] for check in result["checks"]))

    def test_loop_implementation_is_checked_by_its_result(self):
        source = REFERENCE_CODE.replace(
            "def anzahl_geschenke(geschenke):\n"
            "    return len(geschenke)",
            "def anzahl_geschenke(geschenke):\n"
            "    anzahl = 0\n"
            "    for eintrag in geschenke:\n"
            "        anzahl += 1\n"
            "    return anzahl",
        )

        result = check_code(source)

        self.assertTrue(result["checks"][1]["passed"])

    def test_broken_challenge_has_syntax_error(self):
        result = check_code(BUGGY_CODE)
        self.assertFalse(result["syntax_ok"])
        self.assertEqual(result["repairs"], 0)
        self.assertIn("SyntaxError in Zeile", result["error"])
        self.assertIn("^", result["error"])
        self.assertTrue(result["diagnostics"])
        self.assertIn("einzelnes =", result["tips"][0])
        self.assertIn('eintrag["kinder"]', BUGGY_CODE)
        self.assertIn("return len(Geschenk)", BUGGY_CODE)
        self.assertIn('eintrag["kind"] = kind', BUGGY_CODE)
        self.assertIn("return RENNTIERE[2]", BUGGY_CODE)
        self.assertIn('return ["Nordpol"] + "Meran"', BUGGY_CODE)
        self.assertIn('return "Frohe Weihnachten, {kind}!"', BUGGY_CODE)
        self.assertNotIn("#", BUGGY_CODE)

    def test_syntax_fix_earns_only_its_function_checkpoint(self):
        source = BUGGY_CODE.replace(
            'eintrag["kind"] = kind',
            'eintrag["kind"] == kind',
        )
        result = check_code(source)
        self.assertTrue(result["syntax_ok"])
        self.assertEqual(result["repairs"], 1)
        self.assertEqual(result["checks"][2]["name"], "geschenke_fuer")
        self.assertTrue(result["checks"][2]["passed"])
        sort_check = result["checks"][0]
        self.assertFalse(sort_check["passed"])
        self.assertIn('"kinder"', sort_check["message"])
        self.assertIn('"kind"', sort_check["message"])
        self.assertFalse(result["diagnostics"])
        self.assertGreaterEqual(len(result["tips"]), 5)
        self.assertTrue(any("einzelnes Rentier" in message for message in result["tips"]))

    def test_hint_stages_become_more_specific(self):
        source = BUGGY_CODE.replace(
            'eintrag["kind"] = kind',
            'eintrag["kind"] == kind',
        )
        result = check_code(source)

        self.assertEqual(len(result["hint_stages"]), 3)
        self.assertTrue(any("Felder" in tip for tip in result["hint_stages"][0]))
        self.assertTrue(any('"kinder" ist kein Feld' in tip for tip in result["hint_stages"][1]))
        self.assertTrue(any('eintrag["kind"] stehen' in tip for tip in result["hint_stages"][2]))

    def test_replacement_program_is_rejected(self):
        result = check_code('print("Weihnachten gerettet")')
        self.assertTrue(result["syntax_ok"])
        self.assertTrue(result["integrity_error"])
        self.assertEqual(result["repairs"], 0)

    def test_oversized_input_is_rejected(self):
        result = check_code(" " * 12001)
        self.assertFalse(result["syntax_ok"])
        self.assertIn("12.000", result["error"])


if __name__ == "__main__":
    unittest.main()
