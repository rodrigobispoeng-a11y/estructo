"""TR.2 e TR.3 (VI.12, D-2741 e D-2742): temperatura e retração dos pavimentos no pórtico, na grelha, nas combinações e na
ponte com o TQS.

Oráculos independentes do código:
- deformações à mão: α = 1e-5/°C; +20 °C → ε = 2e-4; 10 °C entre as faces de uma viga de 50 cm → κ = 2e-4 1/m;
  retração de 15 °C → ε = −1,5e-4;
- pórtico: as reações de uma ação indireta são autoequilibradas (Σ = 0, corpo livre) e, no aquecimento uniforme de um
  piso simétrico, cada canto anda para fora na direção do centro para ele;
- combinações: a lista do PORFOR.LST do TQS (rodada EST-TEMP-SONDA) transcrita em fatores relativos a γf = 1,4;
- .POR e CARRPOR.DAT sintéticos, no formato lido na mesma rodada.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico import cargas, combinacoes as cbn, contrato as ct, grelha, portico, temperatura as tp
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import arquivo_provisorio as ap
from estructo.tqs import carrpor, ida, temperatura as tqt
from test_pilar_nasce_laje_ip2 import _caso
from test_tqs_ida import edificio_exemplo
from test_tqs_montar import mt


def _aquecido(temperatura=(20.0, 0.0), segunda=None, retracao=None):
    proj, ed, piso, cob, _p3 = _caso()
    piso.temperatura, piso.temperatura_2, piso.retracao = temperatura, segunda, retracao
    return proj, ed, piso, cob


# --- dados do pavimento ---------------------------------------------------------------------------------------------

def test_casos_do_pavimento():
    _proj, ed, piso, _cob = _aquecido((20.0, 10.0), (-15.0, 0.0), 15.0)
    assert tp.variacoes(piso) == {tp.TEMPERATURA_1: (20.0, 10.0), tp.TEMPERATURA_2: (-15.0, 0.0),
                                  tp.RETRACAO: (-15.0, 0.0)}
    assert tp.casos_do_edificio(ed) == [tp.TEMPERATURA_1, tp.TEMPERATURA_2, tp.RETRACAO]
    piso.temperatura, piso.temperatura_2, piso.retracao = (0.0, 0.0), None, -15.0
    assert tp.variacoes(piso) == {tp.RETRACAO: (-15.0, 0.0)}                 # o módulo: retração é sempre encurtamento


def test_arquivo_guarda_os_valores(tmp_path):
    proj, ed, piso, _cob = _aquecido((20.0, 10.0), None, 15.0)
    ap.salvar(proj, tmp_path / "p.estructo")
    lido = ap.abrir(tmp_path / "p.estructo").edificios[0]
    p = next(x for x in lido.pavimentos if x.id == piso.id)
    assert (p.temperatura, p.temperatura_2, p.retracao) == ((20.0, 10.0), None, 15.0)


# --- pórtico e grelha -----------------------------------------------------------------------------------------------

def test_sem_valores_o_portico_e_a_grelha_nao_mudam():
    proj, ed, piso, _cob = _aquecido(None)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, piso.id), piso.id)
    for s in (p, g):
        assert s.deformacoes_impostas == () and not any(c.tipo in (tp.TIPO_TEMPERATURA, tp.TIPO_RETRACAO) for c in s.casos)
        assert tp.no_portico(proj, ed, s) is s


def test_portico_o_piso_com_com_os_valores_a_mao():
    proj, ed, piso, _cob = _aquecido((20.0, 10.0), None, 15.0)
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    vigas = {v.id for v in piso.vigas}
    barras = {b.id: b for b in s.barras}
    nos = {n.id: n for n in s.nos}
    faixas = {b.id for b in s.barras if b.origem[0].motivo == "faixa_laje_pilar_solto"}
    do_piso = [d for d in s.deformacoes_impostas if d.barra_id in faixas]      # a laje do piso dilata, sem gradiente
    assert faixas and {(d.caso, d.barra_id) for d in do_piso} == {(c, b) for c in (tp.TEMPERATURA_1, tp.RETRACAO)
                                                                  for b in faixas}
    assert all(not any(d.curvatura) for d in do_piso)
    t1 = [d for d in s.deformacoes_impostas if d.caso == tp.TEMPERATURA_1 and d.barra_id not in faixas]
    re = [d for d in s.deformacoes_impostas if d.caso == tp.RETRACAO and d.barra_id not in faixas]
    esperadas = {b.id for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id in vigas
                 and b.origem[0].papel == "barra" and b.origem[0].motivo == "trecho_viga"}
    assert {d.barra_id for d in t1} == {d.barra_id for d in re} == esperadas and esperadas
    assert {round(d.eps, 12) for d in t1} == {2e-4} and {round(d.eps, 12) for d in re} == {-1.5e-4}
    for d in t1:
        b = barras[d.barra_id]
        e = np.array([nos[b.no_j].x - nos[b.no_i].x, nos[b.no_j].y - nos[b.no_i].y, 0.0])
        e /= np.linalg.norm(e)
        assert d.curvatura == pytest.approx(tuple(2e-4 * np.cross([0, 0, 1.0], e)), abs=1e-12)
    assert all(not any(d.curvatura) for d in re)
    caso = next(c for c in s.casos if c.id == tp.TEMPERATURA_1)
    assert caso.tipo == tp.TIPO_TEMPERATURA and caso.psi == (0.6, 0.5, 0.3)          # tabela 11.2


def test_portico_reacoes_autoequilibradas_e_cantos_para_fora():
    proj, ed, piso, _cob = _aquecido()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    r = ss.resolver_snapshot(s, tp.TEMPERATURA_1)
    assert np.sum([v[:3] for v in r.reacoes.values()], axis=0) == pytest.approx([0.0, 0.0, 0.0], abs=1e-6)
    assert max(abs(x) for v in r.reacoes.values() for x in v[:3]) > 0.1            # há restrição: há esforço
    cantos = {}
    for x, y in ((0.0, 0.0), (6.0, 0.0), (0.0, 6.0), (6.0, 6.0)):
        no = next(n.id for n in s.nos if abs(n.x - x) < 0.11 and abs(n.y - y) < 0.11 and abs(n.z - 3.0) < 1e-6)
        ux, uy = r.deslocamentos[no][:2]
        assert ux * (x - 3.0) > 0.0 and uy * (y - 3.0) > 0.0
        cantos[(x, y)] = (ux, uy)
    # o vão entre cantos opostos: até a dilatação livre α·ΔT·L = 1e-5·20·6 = 1,2 mm (o P4 desloca o centro do piso, por
    # isso a conta é entre cantos); pilares 20 × 20 restringem pouco: k = 12EI/h³ ≈ 1,2 MN/m contra EA/L ≈ 420 MN/m
    livre = 1.2e-3
    for alongamento in (cantos[(6.0, 0.0)][0] - cantos[(0.0, 0.0)][0], cantos[(0.0, 6.0)][1] - cantos[(0.0, 0.0)][1]):
        assert 0.99 * livre < alongamento < livre


def test_grelha_uniforme_sem_esforco_e_gradiente_autoequilibrado():
    proj, ed, piso, _cob = _aquecido((20.0, 0.0), (0.0, 10.0))
    g = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, piso.id), piso.id)
    livre = ss.resolver_snapshot(g, tp.TEMPERATURA_1)
    assert max((abs(x) for v in livre.reacoes.values() for x in v), default=0.0) < 1e-9
    grad = ss.resolver_snapshot(g, tp.TEMPERATURA_2)
    assert sum(v[2] for v in grad.reacoes.values()) == pytest.approx(0.0, abs=1e-6)
    # face de cima mais quente: o piso arqueia para cima no meio
    meio = min(g.nos, key=lambda n: (n.x - 3.0) ** 2 + (n.y - 3.0) ** 2)
    assert grad.deslocamentos[meio.id][2] > 0.0
    tipos = {b.id: b.tipo for b in g.barras}
    assert {tipos[d.barra_id] for d in g.deformacoes_impostas} == {"grelha_viga", "grelha_laje"}


# --- combinações ----------------------------------------------------------------------------------------------------

CASOS = (ct.CasoAnalise("G", "ELU_vertical", tipo=cb.PERMANENTE),
         ct.CasoAnalise("Q", "ELU_vertical", tipo=cb.VARIAVEL, psi=(0.8, 0.7, 0.6)),
         ct.CasoAnalise("T1", "ELU_horizontal", tipo=tp.TIPO_TEMPERATURA, psi=(0.6, 0.5, 0.3)),
         ct.CasoAnalise("T2", "ELU_horizontal", tipo=tp.TIPO_TEMPERATURA, psi=(0.6, 0.5, 0.3)),
         ct.CasoAnalise("R", "ELU_horizontal", tipo=tp.TIPO_RETRACAO))


def _combinar(casos, coef=cb.Coeficientes(1.4, 1.4, 1.4)):
    saida, _av = cbn.combinacoes(casos, coef, (0.8, 0.7, 0.6), variaveis_sempre=True)
    return saida


def _chave(parcelas):
    return tuple(sorted((c, round(f, 4)) for c, f in parcelas if f))


def test_elu_igual_a_lista_do_porfor():
    """PORFOR.LST, combinações 1 a 16, em fatores absolutos (× 1,4): 0,86 → 1,2; 0,51 → 0,72; 0,8 → 1,12."""
    porfor = [dict(G=1.4, R=1.2), dict(G=1.4), dict(G=1.4, R=1.2, Q=1.4), dict(G=1.4, Q=1.4),
              dict(G=1.4, R=1.2, Q=1.4, T1=0.72), dict(G=1.4, R=1.2, Q=1.4, T2=0.72), dict(G=1.4, Q=1.4, T1=0.72),
              dict(G=1.4, Q=1.4, T2=0.72), dict(G=1.4, R=1.2, Q=1.12, T1=1.2), dict(G=1.4, R=1.2, Q=1.12, T2=1.2),
              dict(G=1.4, Q=1.12, T1=1.2), dict(G=1.4, Q=1.12, T2=1.2)]
    # as 12 e 15 do PORFOR (0,8 Q sem temperatura) são cobertas por 6 e 9: o gerador daqui não as repete
    nossas = {_chave(c.parcelas) for c in _combinar(CASOS) if c.finalidade == cb.ELU}
    assert nossas == {_chave(p.items()) for p in porfor}


def test_quase_permanente_sempre_com_retracao_e_uma_temperatura():
    qp = {_chave(c.parcelas) for c in _combinar(CASOS) if c.finalidade == cb.QUASE_PERMANENTE}
    assert qp == {_chave(dict(G=1.0, R=1.0, Q=0.6, T1=0.3).items()), _chave(dict(G=1.0, R=1.0, Q=0.6, T2=0.3).items())}


def test_as_duas_temperaturas_nunca_juntas_e_nomes_unicos():
    combs = _combinar(CASOS)
    assert not any({"T1", "T2"} <= {c for c, _f in x.parcelas} for x in combs)
    assert len({c.nome for c in combs}) == len(combs)


def test_retracao_favoravel_com_valor_fica_no_lugar_da_de_fora():
    combs = [c for c in _combinar((CASOS[0], CASOS[4]), cb.Coeficientes(1.4, 1.4, 1.4, 1.2, 1.2, 0.9))
             if c.finalidade == cb.ELU]
    assert {_chave(c.parcelas) for c in combs} == {_chave(dict(G=1.4, R=0.9).items()), _chave(dict(G=1.4, R=1.2).items())}


def test_sem_indiretas_a_lista_e_a_de_antes():
    """As quatro finalidades à mão, G e Q (ψ 0,8/0,7/0,6)."""
    lista = {(c.finalidade, _chave(c.parcelas)) for c in _combinar(CASOS[:2])}
    assert lista == {(cb.ELU, (("G", 1.4),)), (cb.ELU, (("G", 1.4), ("Q", 1.4))),
                     (cb.CARACTERISTICA, (("G", 1.0),)), (cb.CARACTERISTICA, (("G", 1.0), ("Q", 1.0))),
                     (cb.FREQUENTE, (("G", 1.0), ("Q", 0.7))), (cb.QUASE_PERMANENTE, (("G", 1.0), ("Q", 0.6)))}


# --- quem usa as combinações ----------------------------------------------------------------------------------------

def test_planta_de_cargas_separa_as_temperaturas():
    """Nomes e COMBFLU do PORFOR.LST (combinações 17 e 18); as duas temperaturas não podem dividir a mesma chave."""
    from estructo.fundacoes import planta_cargas as pc
    casos = (ct.CasoAnalise("Permanente", "ELU_vertical"), ct.CasoAnalise("Variável", "ELU_vertical"),
             ct.CasoAnalise(tp.TEMPERATURA_1, "ELU_horizontal", tipo=tp.TIPO_TEMPERATURA, psi=(0.6, 0.5, 0.3)),
             ct.CasoAnalise(tp.TEMPERATURA_2, "ELU_horizontal", tipo=tp.TIPO_TEMPERATURA, psi=(0.6, 0.5, 0.3)),
             ct.CasoAnalise(tp.RETRACAO, "ELU_horizontal", tipo=tp.TIPO_RETRACAO))
    combs, _av = cbn.combinacoes(casos, cb.Coeficientes(1.4, 1.4, 1.4), (0.8, 0.7, 0.6), variaveis_sempre=True)
    lista = pc.casos_da_planta(SimpleNamespace(casos=casos), combs, 1.4, 0.6)
    curtos = [c.curto for c in lista]
    assert len(curtos) == len(set(curtos)) and {"TEMP1", "TEMP2", "RETR"} <= set(curtos)
    assert "ELU1/ACIDCOMB/PERM+0.86RETR+0.8ACID+0.86TEMP1" in curtos
    flu = [c for c in lista if c.grupo == "COMBFLU" and c.tipo == "combinação"]
    assert [_chave(c.parcelas) for c in flu] == [
        _chave({"Permanente": 1.0, "Variável": 0.6, tp.RETRACAO: 1.0, t: 0.3}.items())
        for t in (tp.TEMPERATURA_1, tp.TEMPERATURA_2)]
    fogo = next(c for c in lista if c.grupo == "FOGO" and c.tipo == "combinação")
    assert _chave(fogo.parcelas) == _chave({"Permanente": 1.0, "Variável": 0.6}.items())


def test_flecha_nao_depende_da_ordem_das_temperaturas():
    """Gradientes opostos: um sobe o meio do piso e o outro desce; a flecha é a do que desce, em qualquer ordem, e passa a
    do piso sem temperatura (superposição: a parcela do gradiente soma à das cargas)."""
    from estructo.analitico import flechas_grelha as fg

    proj, ed, piso, _cob = _aquecido(None)               # o mesmo edifício: a malha depende dos ids

    def flecha(t1, t2):
        piso.temperatura, piso.temperatura_2 = t1, t2
        fl = fg.calcular(proj, ed, piso.id)
        v = fl.verificacoes["visual"]
        return v.lajes[0].at, max(f.at for f in v.vigas), fl.avisos
    direta, inversa, sem = flecha((0.0, 10.0), (0.0, -10.0)), flecha((0.0, -10.0), (0.0, 10.0)), flecha(None, None)
    assert direta[:2] == pytest.approx(inversa[:2], rel=1e-9)
    assert direta[0] > sem[0]
    assert any("a pior de 2" in a for a in direta[2]) and not any("a pior de" in a for a in sem[2])


def test_muro_combinacoes_por_grupo_com_indiretas():
    """G ∈ {1,4; 1,0} × Q ∈ {fora; 1,4} = 4 sem as indiretas. Retração fora ou × 1,2 (2 opções). Para cada temperatura:
    γ·ψ0 = 0,72 com as 4; γ = 1,2 com Q fora (2) ou Q a 1,4·0,7 = 0,98 (2) → 8; duas temperaturas: 16. Sem temperatura: 4.
    Total (4 + 16) × 2 = 40."""
    from estructo.fundacoes.muros import integrado as ig
    casos = [ct.CasoAnalise("PP", "ELU_vertical"), ct.CasoAnalise("Variável", "ELU_vertical"),
             ct.CasoAnalise(tp.TEMPERATURA_1, "ELU_horizontal", tipo=tp.TIPO_TEMPERATURA, psi=(0.6, 0.5, 0.3)),
             ct.CasoAnalise(tp.TEMPERATURA_2, "ELU_horizontal", tipo=tp.TIPO_TEMPERATURA, psi=(0.6, 0.5, 0.3)),
             ct.CasoAnalise(tp.RETRACAO, "ELU_horizontal", tipo=tp.TIPO_RETRACAO)]
    combs = ig.combinacoes_por_grupo(casos, cb.Coeficientes(1.4, 1.0, 1.4), (0.7, 0.6, 0.4))
    chaves = {_chave(c.parcelas) for c in combs}
    assert len(combs) == len(chaves) == 40 == len({c.nome for c in combs})
    assert _chave({"PP": 1.0, "Variável": 0.98, tp.TEMPERATURA_1: 1.2, tp.RETRACAO: 1.2}.items()) in chaves
    assert not any(dict(k).get("Variável") == 1.4 and 1.2 in (dict(k).get(tp.TEMPERATURA_1), dict(k).get(tp.TEMPERATURA_2))
                   for k in chaves)


def test_muro_integrado_calcula_com_temperatura():
    from estructo.fundacoes.muros import integrado as ig
    from test_muro_p6c9a import _modelo
    proj, ed, m = _modelo(L=2.0, tamanho=0.5)[:3]
    m.integrado = True
    ed.pavimentos[-1].temperatura = (20.0, 0.0)
    assert ig.esforcos_globais_do_muro(proj, ed, m)


# --- ponte com o TQS ------------------------------------------------------------------------------------------------

def _por(cotas_tipo=3.0):
    """Pórtico de 2 pisos: barras 1 e 2 no piso de cota 3, barra 3 no de cota 6."""
    return "\n".join([
        "NOS                6", *(f"{k:5d} {x:14.4f} {0.0:9.4f} {z:9.4f}" for k, (x, z) in enumerate(
            ((0, 3.0), (3, 3.0), (6, 3.0), (0, 6.0), (6, 6.0), (0, 0.0)), 1)),
        "BARRAS             3", "    1    1    2", "    2    2    3", "    3    4    5",
        "CASO               1               .0000", "    1  Peso proprio", "CARREG             0",
        "CASO               2               .0000", "    2  Temperatura (1)", "TEMPER             2",
        "    1Z        25.000    15.000    0    0", "    2Z        25.000    15.000    0    0",
        "CASO               3               .0000", "    3  Temperatura (2)", "TEMPER             2",
        "    1Z       -15.000   -15.000    0    0", "    2Z       -15.000   -15.000    0    0",
        "CASO               4               .0000", "    4  Retração", "TEMPER             3",
        "    1Z       -15.000   -15.000    0    0", "    2Z       -15.000   -15.000    0    0",
        "    3Z       -10.000   -10.000    0    0", ""])


def test_importa_do_por(tmp_path):
    _proj, ed, piso, cob = _aquecido(None)
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "FOR0001.POR").write_bytes(_por().encode("cp1252"))
    avisos = tqt.importar(ed, tmp_path)
    assert (piso.temperatura, piso.temperatura_2, piso.retracao) == ((20.0, 10.0), (-15.0, 0.0), 15.0)
    assert (cob.temperatura, cob.temperatura_2, cob.retracao) == (None, None, 10.0)
    assert ed.pavimentos[0].retracao is None and len(avisos) == 1


def test_por_sem_temperatura_nao_muda_nada(tmp_path):
    _proj, ed, piso, _cob = _aquecido(None)
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "FOR0001.POR").write_bytes(b"NOS 1\n")
    assert tqt.importar(ed, tmp_path) == [] and piso.temperatura is None


def _bloco(tipo, nome, gama, usa_fav, fav, psi):
    return "\n".join([f"{tipo}\t// (0)Car (1)Ven (2)Tem (3)Sis (4)Ret (5)Des", "0\t// Versão do caso", nome, nome, nome,
                      "0\t// (-1)esp (0)per (1)aci (2)exc (3..)", f"{gama}\t// GamaF desfavorável",
                      f"{usa_fav}\t// (1) considerar GamaF favorável", f"{fav}\t// GamaF favorável",
                      *(f"{v}\t// Psi{k}" for k, v in enumerate(psi))]) + "\n"


def test_criterios_do_carrpor_so_o_que_difere(tmp_path):
    (tmp_path / "ESPACIAL").mkdir()
    arq = tmp_path / "ESPACIAL" / "CARRPOR.DAT"
    cab = "-1\t// Sinalizador de leitura de versão\n"
    padrao = _bloco(2, "TEMP", 1.2, 1, 0.0, (0.6, 0.5, 0.3)) + _bloco(4, "RETR", 1.2, 1, 0.0, (1.0, 1.0, 1.0))
    arq.write_bytes((cab + padrao).encode("latin-1"))
    assert not {k for k in carrpor.criterios_do_carrpor(tmp_path) if "temperatura" in k or "retracao" in k}
    outro = _bloco(2, "TEMP", 1.4, 1, 0.0, (0.7, 0.5, 0.3)) + _bloco(4, "RETR", 1.1, 1, 0.0, (1.0, 1.0, 1.0))
    arq.write_bytes((cab + outro).encode("latin-1"))
    lidos = carrpor.criterios_do_carrpor(tmp_path)
    assert lidos["gama_temperatura"] == 1.4 and lidos["psi0_temperatura"] == 0.7 and lidos["gama_retracao"] == 1.1
    assert "psi1_temperatura" not in lidos


def test_ida_e_plano_do_montador():
    e = edificio_exemplo()
    assert not any("acoes_indiretas" in p for p in ida.pacote(e)["plantas"])
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    tipo.temperatura, tipo.temperatura_2, tipo.retracao = (20.0, 10.0), (-15.0, 0.0), 15.0
    dados = ida.pacote(e)
    v = next(p["acoes_indiretas"] for p in dados["plantas"] if p["nome"] == "Tipo")
    assert v == {"temperatura": [20.0, 10.0], "temperatura2": [-15.0, 0.0], "retracao": 15.0}
    ops, avisos = mt.plano(dados)
    assert [op[2:] for op in ops if op[0] == "acoes_indiretas"] == [("Tipo", v)]
    assert "ações indiretas" in mt.texto_do_plano(ops, avisos)


def test_montador_grava_a_planta_e_liga_os_casos():
    class Pisos:
        def __init__(self):
            self.v = {}

        def __getattr__(self, nome):
            if nome.startswith("Set"):
                return lambda i, x: self.v.__setitem__((nome[3:], i), x)
            if nome.startswith("Get"):
                return lambda i: self.v.get((nome[3:], i), 0.0)
            raise AttributeError(nome)

    class Casos:
        def __init__(self):
            self.gravados = {}

        def GetLoad(self, prefixo):
            return self.gravados.get(prefixo, tuple([prefixo] * 12) + (0, 0))

        def SetLoad(self, prefixo, *args):
            self.gravados[prefixo] = tuple(args)
            return 0

    mont = mt.Montador.__new__(mt.Montador)
    mont.B, mont.log = SimpleNamespace(PREFIXOTEMP="TEMP", PREFIXORETR="RETR"), lambda *_: None
    pisos, casos = Pisos(), Casos()
    mont._acoes_indiretas(SimpleNamespace(loads=casos), pisos,
                          [("acoes_indiretas", 2, "Tipo", {"temperatura": [20.0, 10.0], "temperatura2": [-15.0, 0.0],
                                                           "retracao": 15.0})])
    assert pisos.v[("TemperatureLongVariation", 2)] == 20.0 and pisos.v[("TemperatureTransVariation", 2)] == 10.0
    assert pisos.v[("TemperatureLongVariation2", 2)] == -15.0 and pisos.v[("ShrinkageVariation", 2)] == 15.0
    assert casos.gravados["TEMP"][12] == 2 and casos.gravados["RETR"][12] == 1
