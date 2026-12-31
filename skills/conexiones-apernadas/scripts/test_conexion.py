"""python -m unittest test_conexion -v   (desde scripts/)

Referencias: AISC Design Examples v14.1 (D.6, D.9, II.C-2) y cálculos a mano.
"""
import contextlib
import copy
import io
import json
import os
import tempfile
import unittest

import conexion as c

P, KIP, KSI = 25.4, 4.44822, 6.894757


def base():
    """2L4x4x3/4 A36, una línea de seis pernos de 7/8", como en el ejemplo II.C-2."""
    return {
        "Pu": 258 * KIP, "perno": {"d": "7/8", "grado": "A325N"},
        "miembro": {"tipo": "angulo", "cantidad": 2, "ala_conectada": 4 * P, "ala_libre": 4 * P,
                    "t": 0.75 * P, "Fy": 36 * KSI, "Fu": 58 * KSI},
        "lineas": [{"y": 2.5 * P, "x": [(1.5 + 3 * i) * P for i in range(6)]}],
        "cartela": {"t": 0.75 * P, "Fy": 36 * KSI, "Fu": 58 * KSI, "borde_fuerza": 1.75 * P,
                    "borde_lateral": [4 * P, 4 * P]}}


def plancha(lineas, **k):
    d = {"Pu": 100, "perno": {"d": "M20", "grado": "8.8N"},
         "miembro": {"tipo": "plancha", "ancho": 200, "t": 10, "Fy": 250, "Fu": 400},
         "lineas": lineas,
         "cartela": {"t": 10, "Fy": 250, "Fu": 400, "borde_fuerza": 40, "borde_lateral": [60, 60]}}
    d.update(k)
    return d


def R(datos, texto):
    f = [f for f in c.calcular(datos)[0] if texto in f[0]]
    assert len(f) == 1, (texto, f)
    return f[0]


def correr(*args):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        cod = c.main(list(args))
    return cod, o.getvalue() + e.getvalue()


class Referencias(unittest.TestCase):
    def test_d6_doble_angulo(self):
        d = base()
        d["perno"] = {"d": "3/4", "grado": "A325N"}
        d["miembro"].update(t=0.5 * P)
        d["lineas"] = [{"y": 2.5 * P, "x": [(1.5 + 3 * i) * P for i in range(8)]}]
        self.assertAlmostEqual(R(d, "Fluencia del área bruta")[2] / KIP, 243, delta=1)
        self.assertAlmostEqual(R(d, "Rotura del área neta")[2] / KIP, 272, delta=1)
        self.assertIn("U = 0.944", c.calcular(d)[3])

    def test_d9_alternados(self):
        pernos = [(0, 2 * P), (2.5 * P, 5 * P), (2.5 * P, 9 * P), (0, 12 * P)]
        self.assertAlmostEqual(c.ancho_neto(pernos, 14 * P, 0.875 * P) / P, 11.54, places=2)

    def test_iic2_bloque_y_aplastamiento(self):
        d = base()
        self.assertAlmostEqual(R(d, "Bloque de corte, miembro")[2] / KIP, 466, delta=1)
        self.assertAlmostEqual(R(d, "desgarro, cartela")[2] / KIP, 393, delta=1)
        self.assertAlmostEqual(R(d, "Corte de pernos")[2] / KIP, 6 * 48.7, delta=2)


class AMano(unittest.TestCase):
    dos = [{"y": 60, "x": [40, 110]}, {"y": 140, "x": [40, 110]}]

    def test_plancha_dos_lineas(self):
        d = plancha(self.dos)
        self.assertAlmostEqual(R(d, "Corte de pernos")[2], 4 * 0.75 * 360 * 314.159 / 1000, places=1)
        # borde: lc = 40 - 11 = 29 → 1,2·29 = 34,8; interior 1,2·48 = 57,6 > 2,4·20 = 48
        self.assertAlmostEqual(R(d, "desgarro, miembro")[2], 0.75 * 2 * (34.8 + 48) * 10 * 0.4, places=1)
        self.assertAlmostEqual(R(d, "Rotura del área neta")[2], 0.75 * (200 - 48) * 10 * 0.4, places=1)
        # U: Agv = 2·110·10, Anv = 2·(110 - 36)·10, Ant = (80 - 24)·10
        u = 0.75 * (min(0.6 * 400 * 1480, 0.6 * 250 * 2200) + 400 * 560) / 1000
        self.assertAlmostEqual(R(d, "Bloque de corte, miembro")[2], u, places=1)
        lw = 80 + 2 * 70 * 0.57735
        self.assertAlmostEqual(R(d, "Fluencia en Whitmore")[2], 0.9 * 250 * lw * 10 / 1000, places=1)

    def test_bloque_parcial_usa_su_fraccion(self):
        # Línea 1 pegada al borde: el bloque L de esa línea lleva la mitad de los pernos.
        d = plancha([{"y": 30, "x": [40, 110]}, {"y": 150, "x": [40, 110]}])
        d["miembro"]["ancho"] = 300
        f = R(d, "Bloque de corte, miembro")
        self.assertIn("línea 1 → borde y menor, 50% de Pu", f[0])
        rn = 0.75 * (min(0.6 * 400 * 740, 0.6 * 250 * 1100) + 400 * 180) / 1000
        self.assertAlmostEqual(f[2], rn, places=1)
        self.assertAlmostEqual(f[3], 50 / rn, places=3)

    def test_whitmore_se_corta_en_el_borde(self):
        d = plancha(self.dos)
        d["cartela"]["borde_lateral"] = [30, 60]
        lw = 80 + 30 + 70 * 0.57735
        self.assertAlmostEqual(R(d, "Fluencia en Whitmore")[2], 0.9 * 250 * lw * 10 / 1000, places=1)

    def test_conexion_larga_y_deslizamiento(self):
        d = plancha([{"y": 100, "x": [40 + 100 * i for i in range(11)]}], deslizamiento={"mu": 0.3})
        d["perno"]["grado"] = "A325N"
        self.assertAlmostEqual(R(d, "Corte")[2], 11 * 0.75 * 370 * 0.833 * 314.159 / 1000, places=1)
        self.assertAlmostEqual(R(d, "Deslizamiento")[2], 11 * 0.3 * 1.13 * 142, places=1)


class Detallamiento(unittest.TestCase):
    def estado(self, d, texto):
        return [g[4] for g in c.calcular(d)[1] if g[0] == texto]

    def test_paso_corto(self):
        d = plancha([{"y": 100, "x": [40, 90]}])
        self.assertEqual(self.estado(d, "Espaciamiento mínimo"), ["NO CUMPLE"])

    def test_borde_entre_d_y_tabla_es_aviso(self):
        d = plancha([{"y": 100, "x": [23, 90]}])
        self.assertEqual(self.estado(d, "Miembro, borde en la fuerza, tabla"), ["AVISO"])
        d = plancha([{"y": 100, "x": [19, 90]}])
        self.assertEqual(self.estado(d, "Miembro, borde en la fuerza, mín."), ["NO CUMPLE"])

    def test_paso_maximo_intemperie(self):
        d = plancha([{"y": 100, "x": [40, 200]}])
        self.assertEqual(self.estado(d, "Espaciamiento máximo en la línea"), ["OK"])
        d["intemperie"] = True
        self.assertEqual(self.estado(d, "Espaciamiento máximo en la línea"), ["NO CUMPLE"])

    def test_filete(self):
        d = base()
        d["miembro"]["k"], d["perno"]["golilla"] = 50, 44
        self.assertEqual(self.estado(d, "Golilla fuera del filete (y − k)"), ["NO CUMPLE"])


class Gramil(unittest.TestCase):
    def test_aisc(self):
        self.assertEqual(c.gramil("AISC", 102, 1)[0], [63.5])
        ys = c.gramil("AISC", 152, 2)[0]
        self.assertAlmostEqual(ys[0], 2.25 * P)
        self.assertAlmostEqual(ys[1], 4.75 * P)

    def test_no_sustituye_ni_inventa(self):
        for args, texto in ((("--sistema", "ICHA", "--ala", "100"), "No se reemplaza por valores AISC"),
                            (("--sistema", "AISC", "--ala", "100"), "--sistema ICHA"),
                            (("--sistema", "AISC", "--ala", "102", "--lineas", "2"), "no admite dos líneas")):
            cod, sal = correr("gramil", *args)
            self.assertEqual(cod, 2)
            self.assertIn(texto, sal)

    def test_ala_metrica_no_pasa_por_pulgadas(self):
        for ala in (45, 50, 75, 100, 150):
            with self.subTest(ala=ala), self.assertRaises(c.ErrorDatos):
                c.gramil("AISC", ala, 1)
        for ala, g in ((51, 1.125), (64, 1.375), (76, 1.75), (89, 2), (127, 3), (203, 4.5)):
            with self.subTest(ala=ala):
                self.assertAlmostEqual(c.gramil("AISC", ala, 1)[0][0], g * P)

    def test_tabla_externa(self):
        # Valores ficticios: solo prueban la lectura del archivo.
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "t.json")
            with open(f, "w", encoding="utf-8") as h:
                json.dump({"fuente": "prueba", "gramiles": {"100": {"g": 51, "d_max": 17}}}, h)
            a = ("gramil", "--sistema", "ICHA", "--tabla", f, "--ala")
            self.assertEqual(correr(*a, "100", "--perno", "M16")[0], 0)
            self.assertEqual(correr(*a, "100", "--perno", "M20")[0], 1)
            self.assertEqual(correr(*a, "90")[0], 2)


class Entrada(unittest.TestCase):
    def test_errores(self):
        def con(f):
            d = copy.deepcopy(base())
            f(d)
            return d
        casos = [
            con(lambda d: d["miembro"].pop("Fu")),
            con(lambda d: d["miembro"].update(Fv=1)),
            con(lambda d: d.update(Pu=-1)),
            con(lambda d: d["perno"].update(d="M21")),
            con(lambda d: d["perno"].update(grado="8.8")),
            con(lambda d: d["perno"].update(planos=1)),
            con(lambda d: d["lineas"][0].update(y=99)),
            con(lambda d: d["lineas"][0].update(x=[40])),
            con(lambda d: d["lineas"][0].update(x=[40, 50])),
        ]
        for d in casos:
            with self.assertRaises(c.ErrorDatos):
                c.calcular(d)

    def test_ejemplo_y_codigo_de_salida(self):
        aqui = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplo.json")
        cod, sal = correr("calcular", aqui)
        self.assertEqual(cod, 0, sal)
        with open(aqui, encoding="utf-8") as f:
            d = json.load(f)
        d["Pu"] = 900
        with tempfile.TemporaryDirectory() as t:
            f2 = os.path.join(t, "x.json")
            with open(f2, "w", encoding="utf-8") as h:
                json.dump(d, h)
            self.assertEqual(correr("calcular", f2)[0], 1)


if __name__ == "__main__":
    unittest.main()
