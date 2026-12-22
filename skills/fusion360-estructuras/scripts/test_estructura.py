"""python -m unittest test_estructura   (desde scripts/). No necesita Fusion."""
import contextlib
import copy
import io
import json
import math
import os
import tempfile
import unittest

import estructura as e

AQUI = os.path.dirname(os.path.abspath(__file__))
PERF = {"H": {"tipo": "HSS", "b": 100, "h": 100, "t": 6, "r_ext": 0},
        "L": {"tipo": "L", "a": 100, "b": 100, "t": 10},
        "W": {"tipo": "W", "d": 207, "bf": 133, "tf": 8.4, "tw": 5.8, "r": 10}}


def modelo(**k):
    d = {"nombre": "x", "material": "A36", "perfiles": PERF}
    d.update(k)
    return d


def pieza(d, marca):
    return next(p for p in e.resolver(d)[0]["piezas"] if p["marca"] == marca)


def m(**k):
    d = {"marca": "M", "perfil": "H", "p0": [0, 0, 0], "p1": [1000, 0, 0]}
    d.update(k)
    return d


class Geometria(unittest.TestCase):
    def test_area_con_filetes(self):
        A, cg = e.area_centro(e.seccion(PERF["W"], "W"))
        self.assertAlmostEqual(A, 2 * 133 * 8.4 + 190.2 * 5.8 + (4 - math.pi) * 100, delta=A * 1e-4)  # arcos discretizados
        self.assertAlmostEqual(cg[0], 0, places=6)

    def test_centroide_angulo(self):
        _, cg = e.area_centro(e.seccion(PERF["L"], "L"))
        self.assertAlmostEqual(cg[0], (1000 * 50 + 900 * 5) / 1900, places=4)

    def test_ejes_mano_derecha_y_vertical(self):
        for p1 in ([0, 0, 5], [0, 0, -5], [3, 0, 4], [1, 2, 3]):
            U, V, W = e.ejes([0, 0, 0], p1, 25, "")
            for a, b in zip(e.cruz(U, V), W):
                self.assertAlmostEqual(a, b)
        self.assertEqual([round(x, 9) + 0 for x in e.ejes([0, 0, 0], [5, 0, 0], 0, "")[1]], [0, 0, 1])

    def test_corte_a_45(self):
        p = pieza(modelo(miembros=[m(fin={"plano": {"punto": [1000, 0, 0], "normal": [1, 1, 0]}})]), "M")
        self.assertAlmostEqual(p["largo"], 1050, places=4)      # largo de compra: hasta la punta
        self.assertAlmostEqual(p["vol"], 94 * 6 * 4 * 1000, delta=1)  # volumen: hasta el eje

    def test_corte_en_cara_de_columna(self):
        k = {"plano": {"punto": [50, 0, 0], "normal": [1, 0, 0]}}
        p = pieza(modelo(miembros=[m(p1=[2000, 0, 1600], inicio=k)]), "M")
        L, c = math.hypot(2000, 1600), 2000 / math.hypot(2000, 1600)
        self.assertAlmostEqual(p["vol"] / (94 * 24), L - 50 / c, delta=0.01)

    def test_agujero_descuenta_solo_su_rango(self):
        base = pieza(modelo(miembros=[m(perfil="W")]), "M")["vol"]
        h = {"s": [100, 200], "pos": 40, "dir": "v", "d": 18}
        ambas = pieza(modelo(miembros=[m(perfil="W", agujeros=[h])]), "M")["vol"]
        una = pieza(modelo(miembros=[m(perfil="W", agujeros=[dict(h, rango=[-110, 0])])]), "M")["vol"]
        self.assertAlmostEqual(base - ambas, 4 * math.pi * 81 * 8.4, places=2)
        self.assertAlmostEqual(base - una, 2 * math.pi * 81 * 8.4, places=2)

    def test_gramil_queda_sobre_el_eje_de_trabajo(self):
        p = pieza(modelo(miembros=[m(perfil="L", insercion=[-6, 60])]), "M")
        U, V, W, o = p["pos"][0]
        self.assertEqual([round(a - 6 * b + 60 * c, 6) + 0 for a, b, c in zip(o, U, V)], [0, 0, 0])


class Datos(unittest.TestCase):
    PL = {"marca": "P", "t": 10, "origen": [0, 0, 0], "contorno": [[0, 0], [100, 0], [100, 50], [0, 50]]}

    def test_misma_marca_se_agrupa(self):
        p = pieza(modelo(miembros=[m(), m(p0=[0, 0, 0], p1=[0, 0, 1000])]), "M")
        self.assertEqual(len(p["pos"]), 2)

    def test_errores(self):
        casos = {
            "geometría distinta": modelo(miembros=[m(), m(p1=[1200, 0, 0])]),
            "no definido": modelo(miembros=[m(perfil="Z")]),
            "no reconocidos": modelo(miembros=[m(giros=3)]),
            "largo nulo": modelo(miembros=[m(p1=[0, 0, 0])]),
            "se cruzan": modelo(miembros=[m(inicio={"retiro": 600}, fin={"retiro": 500})]),
            "paralelo": modelo(miembros=[m(fin={"plano": {"punto": [0, 0, 0], "normal": [0, 0, 1]}})]),
            "fuera del elemento": modelo(miembros=[m(agujeros=[{"s": 5, "pos": 0, "dir": "v", "d": 20}])]),
            "no atraviesa": modelo(miembros=[m(perfil="L", insercion=[0, 0], agujeros=[
                {"s": 50, "pos": 60, "dir": "v", "d": 20, "rango": [20, 90]}])]),
            "cortando el borde": modelo(planchas=[dict(self.PL, agujeros=[[5, 25, 20]])]),
            "perpendiculares": modelo(planchas=[dict(self.PL, u=[1, 0, 0], v=[1, 1, 0])]),
            "demasiado grande": modelo(planchas=[dict(self.PL, contorno=[[0, 0, 60], [100, 0], [100, 50], [0, 50]])]),
            "marcas existentes": modelo(miembros=[m()], contactos_permitidos=[["M", "Q"]]),
            "no hay miembros": modelo(),
        }
        for texto, d in casos.items():
            with self.subTest(texto), self.assertRaisesRegex(e.ErrorDatos, texto):
                e.resolver(copy.deepcopy(d))

    def test_aviso_de_catalogo(self):
        d = modelo(miembros=[m()])
        d["perfiles"] = {"H": dict(PERF["H"], kgm=25)}
        self.assertIn("catálogo", e.resolver(d)[1][0])


class Consola(unittest.TestCase):
    def test_lista_y_script(self):
        ej = os.path.join(AQUI, "ejemplo.json")
        o = io.StringIO()
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(o):
            sal, tabla = os.path.join(t, "m.py"), os.path.join(t, "l.csv")
            self.assertEqual(e.main(["lista", ej, "--csv", tabla]), 0)
            self.assertEqual(e.main(["script", ej, "-o", sal]), 0)
            with open(sal, encoding="utf-8") as f:
                s = f.read()
            with open(tabla, encoding="utf-8-sig") as f:
                self.assertEqual(len(f.readlines()), 8)
        compile(s, "m.py", "exec")
        self.assertNotIn("MODELO = None", s)
        self.assertNotIn('HUELLA = ""', s)
        self.assertIn("Total: 340.3 kg", o.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(e.main(["lista", "no_existe.json"]), 2)


if __name__ == "__main__":
    unittest.main()
