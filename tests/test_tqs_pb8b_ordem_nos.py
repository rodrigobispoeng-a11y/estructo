"""PB.8b (OBRA-3, V304 × P103, D-1250): os trechos das vigas vão antes dos tipos dos nós, e a planta com trechos faz uma
só passada de interseções.

Oráculo (raciocínio à mão sobre o comportamento medido na rodada 3 da OBRA-3, D-1179): `DoIntersections` refaz os nós
da planta e eles voltam a «indefinido» (0). Na ordem antiga (cruzamentos, depois trechos com `DoIntersections`), a marca
«apoia em pilar» (4) dada ao nó da V304 no P103 voltava a 0 só na planta em que a V310 tinha trecho. O dublê abaixo
reproduz esse comportamento: cada `DoIntersections` zera os tipos; o resultado esperado é o nó com 4 no fim e uma só
chamada de `DoIntersections` na planta."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("montar_no_tqs", RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py")
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)


class _No:
    def __init__(self, x, y):
        self.nodeX, self.nodeY, self.crossingType = x, y, 0


class _Viga:
    def __init__(self, titulo, nos):
        self.beamIdent = SimpleNamespace(objectTitle=titulo, objectNumber=0)
        self.nos = [_No(*p) for p in nos]
        self.trechos = {}

    def NumNodes(self):
        return len(self.nos)

    def GetBeamNode(self, k):
        return self.nos[k]

    def SetSegmentBeamGeometryDefined(self, k, v):
        self.trechos[k] = SimpleNamespace(width=0, depth=0, eccentricity=0, recess=0)

    def GetSegmentBeamGeometry(self, k):
        return self.trechos[k]


class _Piso:
    def __init__(self, vigas):
        self.vigas, self.passadas = vigas, 0
        self.util = SimpleNamespace(DoIntersections=self._intersecoes)
        self.iterator = SimpleNamespace(GetNumObjects=lambda t: len(self.vigas), GetObject=lambda t, i: self.vigas[i])

    def _intersecoes(self):
        self.passadas += 1
        for v in self.vigas:
            for n in v.nos:
                n.crossingType = 0                   # o comportamento medido: as interseções refeitas zeram as marcas


def _montador():
    M = SimpleNamespace(TYPE_VIGAS=1, BEAMCROSSING_CRUZAMENTO=2, BEAMCROSSING_INDEFINIDO=0, BEAMCROSSING_APOIAPILAR=4)
    m = mt.Montador(SimpleNamespace(), M, log=lambda *_: None)
    return m


def _cenario():
    # V304 de (0; 0) a (500; 0) com nó em (250; 0) dentro do P103 (40 × 40 centrado em (250; 0)), que morre na planta;
    # V310 em outro ponto, de (0; 400) a (600; 400), com nó em (300; 400) e dois trechos (20/50 e 20/30)
    v304 = _Viga("V304", [(0, 0), (250, 0), (500, 0)])
    v310 = _Viga("V310", [(0, 400), (300, 400), (600, 400)])
    piso = _Piso([v304, v310])
    m = _montador()
    m._viga = lambda f, t: next(v for v in f.vigas if v.beamIdent.objectTitle == t)
    p103 = ((230, -20), (270, -20), (270, 20), (230, 20))
    trechos = [[(0, 400), (300, 400), (600, 400)], [(20, 50, 0), (20, 30, 0)]]
    ops = [("pilares_que_morrem", "03-COBERTURA", (p103,)),
           ("viga_trechos", "03-COBERTURA", "V310", trechos[0], trechos[1])]
    return m, piso, v304, v310, ops


def test_no_no_pilar_que_morre_fica_apoia_em_pilar_com_trecho_na_planta(monkeypatch):
    m, piso, v304, v310, ops = _cenario()
    monkeypatch.setattr(mt, "geometria_por_no", lambda pontos, por, nos: [(0, 20, 50, 0, 0), (1, 20, 30, 0, 0)])
    m._nos_e_trechos(lambda pl: piso, ops)
    assert v304.nos[1].crossingType == 4             # «apoia em pilar» sobreviveu
    assert piso.passadas == 1                        # uma só passada de interseções na planta
    assert (v310.trechos[0].depth, v310.trechos[1].depth) == (50, 30)


def test_planta_sem_trechos_refaz_as_intersecoes_uma_vez():
    m, piso, v304, _, ops = _cenario()
    m._nos_e_trechos(lambda pl: piso, ops[:1])
    assert v304.nos[1].crossingType == 4 and piso.passadas == 1


def test_pilar_que_nasce_em_pilar_acima_da_fundacao_pode_nascer_fora_do_piso_fundacao():
    """PB.8b (OBRA-3 P103 sobre o P2, D-1250): o pilar que nasce na planta mais baixa não leva a marca; o que nasce em
    pilar numa planta de cima («NAS AP2» do P103 na 02-SUPERIOR) leva."""
    import copy

    from tests.test_tqs_pb8b_tor_fle_dft_compat import _edificio
    from estructo.tqs import ida
    pac = ida.pacote(_edificio())
    topo = copy.deepcopy(pac["plantas"][-1])
    topo["nome"] = "Topo"
    pac["plantas"].append(topo)
    p2 = next(p for p in pac["pilares"] if p["nome"] == "P2")
    p3 = copy.deepcopy(p2)
    p3.update(nome="P3", id="P3", nasce=pac["plantas"][1]["nome"], morre="Topo", nasce_em=mt.NASCE_EM_FUNDACAO,
              lances=[{**p2["lances"][-1], "planta": "Topo"}])
    p3.pop("dft", None)
    pac["pilares"].append(p3)
    ops, _ = mt.plano(pac)
    assert ("pilar_fora_fundacao", "P3") in ops
    assert not any(op[0] == "pilar_fora_fundacao" and op[1] in ("P1", "P2") for op in ops)
