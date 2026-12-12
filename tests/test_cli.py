import unittest

from branch.cli import BranchCLI


def run_cli(*answers):
    inputs = iter(answers)
    printed = []

    def fake_input(_prompt):
        try:
            return next(inputs)
        except StopIteration:
            raise EOFError from None

    cli = BranchCLI(input_fn=fake_input, output_fn=printed.append)
    cli.run()
    return cli, "\n".join(printed)


class CliTests(unittest.TestCase):
    def test_full_session(self):
        cli, out = run_cli("1", "Ana", "2", "1", "Luis", "1", "1", "Eva", "retiro", "3", "4", "2", "2", "5")
        self.assertIn("Ticket emitido: #001 Ana · Retiros", out)
        self.assertIn("Ticket emitido: #002 Luis · Depósitos", out)
        self.assertIn("Ticket emitido: #003 Eva · Retiros", out)
        self.assertIn("Retiros (2):", out)
        self.assertIn("total: 3", out)
        self.assertIn("Llamando a #001 Ana", out)
        self.assertEqual(cli.queue.stats()["total"], 2)

    def test_invalid_inputs_do_not_crash(self):
        cli, out = run_cli("0", "abc", "1", "Ana", "hipoteca", "1", "", "1", "2", "9", "5")
        self.assertEqual(out.count("Opción no válida"), 2)
        self.assertIn("Tipo de servicio no válido: 'hipoteca'", out)
        self.assertIn("El nombre del cliente es obligatorio", out)
        self.assertIn("Tipo de servicio no válido: '9'", out)
        self.assertEqual(cli.queue.stats()["total"], 0)

    def test_empty_service_is_graceful(self):
        _, out = run_cli("2", "3", "3", "4", "5")
        self.assertIn("No hay clientes esperando para Gestión de cuenta.", out)
        self.assertIn("(nadie en espera)", out)
        self.assertIn("total: 0", out)

    def test_end_of_input_exits_cleanly(self):
        _, out = run_cli("1", "Ana")
        self.assertIn("Saliendo", out)


if __name__ == "__main__":
    unittest.main()
