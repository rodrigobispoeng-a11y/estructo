"""P.6c8d1: cálculo do muro do modelo (estabilidade + dimensionamento) e os avisos MUR da Central.

Oráculos [C] à mão, os do T1 do `test_muro_p6c8a` (H = 3; B = 2; a = 0,3; t = 0,2; h = 0,3; γ = 18; φ' = 30°;
q = 10 kPa; φ' da base 30°, atrito tg 20°; σadm = 200 kPa):
- com drenagem eficaz: FS_tomb = 111,525/42 = 2,655 (atende 2,0); FS_desl = 101,4·tg 20°/37 = 0,99747 < 1,5
  (MUR-02, "1,00 < 1,50"); e/B = (1 − 69,525/101,4)/2 = 0,157175 (atende 1/6; não atende 0,15 → MUR-03,
  "0,157 > 0,150"); σmáx = 116,4/2·(1 + 6·e/2) = 100,3875 kPa (com σadm = 90: MUR-04, "100,4 kPa > 90,0 kPa");
- sem drenagem (desmarcada no muro, D-279; aterro saturado, γsat = 20): FS_tomb = 1,057826 < 2,0 (MUR-01, "1,06 < 2,00") e o aviso da
  hipótese conservadora (MUR-10).
"""
import math

import pytest

from estructo import avisos as av
from estructo.fundacoes.muros import central as mc
from estructo.modelo import Criterio, Projeto
from estructo.modelo import muros as mu
from tests.test_muro_p6c8a import _caso


def _codigos(lista):
    return [a.codigo for a in lista]


def _avisos(ed, m, projeto=None):
    r = mc.calcular_muro(projeto, ed, m)
    return mc.avisos_de_muros(projeto, ed, {m.id: r})


def test_oraculos_auxiliares():
    assert 101.4 * math.tan(math.radians(20.0)) / 37.0 == pytest.approx(0.99747, abs=1e-5)
    assert (1 - 69.525 / 101.4) / 2 == pytest.approx(0.157175, abs=1e-6)
    e = 1.0 - (111.525 + 18.75 - 42.0) / 116.4
    assert 116.4 / 2.0 * (1.0 + 6.0 * e / 2.0) == pytest.approx(100.3875, abs=1e-4)


def test_calcular_muro_junta_estabilidade_e_dimensionamento():
    ed, m = _caso(drenagem_eficaz=True)
    r = mc.calcular_muro(None, ed, m)
    assert r.estabilidade.etapas[0].checks[0]["valor"] == pytest.approx(111.525 / 42.0, rel=1e-9)
    assert r.dimensionamento.arranjo is not None and r.erro is None
    assert r.estado == mc.es.NAO_ATENDE                                     # deslizamento 0,997 < 1,5


def test_deslizamento_com_drenagem():
    ed, m = _caso(drenagem_eficaz=True)
    lista = _avisos(ed, m)
    (a,) = [x for x in lista if x.codigo == "MUR-02"]
    assert a.gravidade == av.ERRO and "1,00 < 1,50" in a.mensagem and a.mensagem.startswith("M1 (Térreo): ")
    assert (a.elemento_id, a.origem, a.pavimento_id) == (m.id, av.MUROS, ed.pavimentos[0].id)
    assert a.ponto == pytest.approx((5.0, 0.0))
    assert "MUR-01" not in _codigos(lista) and "MUR-03" not in _codigos(lista) and "MUR-04" not in _codigos(lista)
    assert "MUR-10" not in _codigos(lista)


def test_tombamento_sem_drenagem_e_aviso_da_hipotese():
    ed, m = _caso(gama_sat=20.0, drenagem_eficaz=False)
    lista = _avisos(ed, m)
    (a,) = [x for x in lista if x.codigo == "MUR-01"]
    assert a.gravidade == av.ERRO and "1,06 < 2,00" in a.mensagem
    (h,) = [x for x in lista if x.codigo == "MUR-10"]
    assert h.gravidade == av.AVISO and "D-279" in h.mensagem


def test_excentricidade_e_tensao():
    ed, m = _caso(drenagem_eficaz=True, tensao_admissivel=90.0)
    pr = Projeto(edificios=[ed], criterios=[Criterio("muros_e_max", 0.15)])
    lista = _avisos(ed, m, pr)
    (e,) = [x for x in lista if x.codigo == "MUR-03"]
    assert e.gravidade == av.ERRO and "0,157 > 0,150" in e.mensagem
    (s,) = [x for x in lista if x.codigo == "MUR-04"]
    assert s.gravidade == av.ERRO and "100,4 kPa > 90,0 kPa" in s.mensagem


def test_pior_etapa_e_contagem():
    """[C] Duas etapas com o aterro todo (2,7 m) e drenagem eficaz; q = 10 na A e 20 na B. Deslizamento (o T1):
    A: 101,4·tg 20°/37 = 0,99747; B: ΣEh = 27 + (1/3)·20·3 = 47, FS = 101,4·tg 20°/47 = 0,78524. As duas não atendem:
    a linha cita a B (a pior) e conta a A. Tombamento: B: M_tomb = 27 + 20·1,5 = 57, FS = 111,525/57 = 1,95658 < 2;
    A: 2,655 atende: a linha não conta outra etapa."""
    assert 101.4 * math.tan(math.radians(20.0)) / 47.0 == pytest.approx(0.78524, abs=1e-5)
    assert 111.525 / 57.0 == pytest.approx(1.95658, abs=1e-5)
    ed, m = _caso(drenagem_eficaz=True, etapas=[mu.EtapaMuro("A", altura_aterro=2.7, sobrecarga=10.0),
                                                mu.EtapaMuro("B", altura_aterro=2.7, sobrecarga=20.0)])
    lista = _avisos(ed, m)
    (d,) = [x for x in lista if x.codigo == "MUR-02"]
    assert "0,79 < 1,50 na etapa B (e mais 1 etapa)" in d.mensagem
    (t,) = [x for x in lista if x.codigo == "MUR-01"]
    assert "1,96 < 2,00 na etapa B (" in t.mensagem and "e mais" not in t.mensagem


def _sintetico(checks_por_etapa):
    """Resultado montado à mão (checks no formato do motor) para os caminhos que o T1 não alcança."""
    etapas = tuple(mc.es.EtapaVerificada(nome, tuple(checks), mc.es.NAO_ATENDE) for nome, checks in checks_por_etapa)
    return mc.ResultadoMuro(mc.es.ResultadoEstabilidade(etapas, hipoteses=(mc.es.COM_DRENAGEM,)),
                            mc.dm.ResultadoDimensionamento(etapas=()))


def _ck(verificacao, estado, valor, limite, detalhe=""):
    return dict(verificacao=verificacao, estado=estado, valor=valor, limite=limite, detalhe=detalhe, fonte="")


def test_e_b_e_tensao_escolhem_o_maior_e_tratam_a_resultante_fora():
    na = mc.es.NAO_ATENDE
    r = _sintetico([("A", [_ck("Excentricidade e/B", na, 0.20, 1 / 6), _ck("Tensão na base σmáx", na, 250.0, 200.0)]),
                    ("B", [_ck("Excentricidade e/B", na, 0.30, 1 / 6), _ck("Tensão na base σmáx", na, 220.0, 200.0)])])
    lista = mc.avisos_de_muro("M1", "id", "p", (0.0, 0.0), r)
    (e,) = [x for x in lista if x.codigo == "MUR-03"]
    assert "e/B 0,300 > 0,167 na etapa B (e mais 1 etapa)" in e.mensagem
    (s,) = [x for x in lista if x.codigo == "MUR-04"]
    assert "250,0 kPa > 200,0 kPa na etapa A (e mais 1 etapa)" in s.mensagem
    r = _sintetico([("A", [_ck("Excentricidade e/B", na, 0.30, 1 / 6)]),
                    ("B", [_ck("Excentricidade e/B", na, math.inf, 1 / 6), _ck("Tensão na base σmáx", na, math.inf,
                                                                                  200.0)])])
    textos = [x.mensagem for x in mc.avisos_de_muro("M1", "id", "p", (0.0, 0.0), r)]
    assert any("resultante fora da base (muro instável) na etapa B (e mais 1 etapa)" in t for t in textos)
    assert not any("inf" in t for t in textos)


def test_area_comprimida_sem_sinal_falso():
    """Critério e/B máx. 0,4 (aceito até 0,5): e/B = 0,30 está dentro, mas a fração comprimida 3·(1/2 − 0,30) = 0,6 <
    2/3 (D-32): o motor marca Não atende e a mensagem não pode dizer "0,300 > 0,400"."""
    assert 3 * (0.5 - 0.30) == pytest.approx(0.6) and 0.6 < 2 / 3
    r = _sintetico([("A", [_ck("Excentricidade e/B", mc.es.NAO_ATENDE, 0.30, 0.40)])])
    (e,) = mc.avisos_de_muro("M1", "id", "p", (0.0, 0.0), r)
    assert e.codigo == "MUR-03" and "área comprimida abaixo de 2/3·B" in e.mensagem and ">" not in e.mensagem


def test_nao_verificado_vira_mur05():
    r = _sintetico([("A", [_ck("Tensão na base σmáx", mc.es.NAO_VERIFICADO, 150.0, None, "σadm não comparada")])])
    (a,) = mc.avisos_de_muro("M1", "id", "p", (0.0, 0.0), r)
    assert (a.codigo, a.gravidade) == ("MUR-05", av.AVISO) and "σadm não comparada" in a.mensagem


def test_verificacao_estrutural_e_bitolas():
    """Sem drenagem o fuste pede Ø 25 c/10 e a distribuição não atende (o motor do app): MUR-06 (erro) e MUR-07
    (aviso da bitola sem opção)."""
    ed, m = _caso(gama_sat=20.0, drenagem_eficaz=False)
    r = mc.calcular_muro(None, ed, m)
    falhas = [c for et in r.dimensionamento.etapas for c in et.checks
              if c["estado"] == mc.es.NAO_ATENDE and not c.get("informativo")]
    lista = mc.avisos_de_muros(None, ed, {m.id: r})
    assert len(falhas) > 1
    (a,) = [x for x in lista if x.codigo == "MUR-06"]
    v = falhas[0]["verificacao"]
    assert a.gravidade == av.ERRO and f"{falhas[0]['elemento']}, {v[0].lower()}{v[1:]} não atende" in a.mensagem
    assert f"e mais {len(falhas) - 1} verificações" in a.mensagem
    assert r.dimensionamento.avisos
    (b,) = [x for x in lista if x.codigo == "MUR-07"]
    assert b.gravidade == av.AVISO and "fuste, face do aterro: nenhuma bitola" in b.mensagem


def test_erro_de_dado_e_sem_resultado():
    ed, m = _caso(tensao_admissivel=None)
    lista = _avisos(ed, m)
    assert _codigos(lista) == ["MUR-08"] and lista[0].gravidade == av.AVISO
    assert _codigos(mc.avisos_de_muros(None, ed, {})) == ["MUR-09"]


def test_central_registra_os_muros():
    ed, _m = _caso(drenagem_eficaz=True)
    assert (av.MUROS, "estructo.fundacoes.muros.central", "avisos_de_muros") in av.FRENTES_COM_RESULTADO
    pr = Projeto(edificios=[ed])
    central = av.montar_central(pr, ed, {av.MUROS: mc.calcular_muros(pr, ed)})
    assert "MUR-02" in [a.codigo for a in central.avisos() if a.origem == av.MUROS]


pytest.importorskip("PySide6")
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_textos_da_tabela():
    from estructo_ui.janelas import calculo_muro as jc
    assert jc.texto_valor(0.99747, "FS deslizamento") == "1,00"
    assert jc.texto_valor(0.157175, "Excentricidade e/B") == "0,157"
    assert jc.texto_valor(7.321e-4, "Flexão — face do aterro") == "7,32 cm²/m"
    assert jc.texto_valor(0.039, "Fissuração (ELS-W)") == "0,039 mm"
    assert jc.texto_valor(math.inf, "Tensão na base σmáx") == "fora da base"
    assert jc.texto_valor(None, "FS tombamento") == "—" and jc.texto_valor(0.2, "Ancoragem fuste→base") == "—"
    arr = mu.ArranjoMuro()
    assert jc.texto_arranjo(arr).startswith("fuste, face do aterro Ø 10,0 c/ 15,0 cm; fuste, face livre Ø 8,0 c/ 20,0")


def test_janela_calcular_muro(janela_planta):
    from estructo.modelo import comandos as cmd
    from estructo_ui.janelas import calculo_muro as jc
    janela, _planta, ed, tipo = janela_planta
    assert janela.calcular_muro_selecionado() is None                       # nada selecionado
    m1 = mu.Muro(nome="M1", pontos=[(30.0, 40.0), (40.0, 40.0)], tensao_admissivel=200.0,
                 atrito_base=math.radians(30.0), drenagem_eficaz=True,
                 integrado=False)                       # o isolado (o integrado: P.6c9b)
    assert janela._executar_dominio(cmd.criar(ed, m1, tipo.id))
    janela._ao_clicar_no_3d(m1.id, False)
    jm = janela.calcular_muro_selecionado()
    assert jm is not None and jm.resultado is not None and jm.resultado.erro is None
    m = tipo.muros[0]
    assert jm.tabela.rowCount() == len(jc.linhas_do_resultado(jm.resultado)) > 4
    assert jm.arranjo.text().startswith("Arranjo adotado (envoltória das etapas): fuste, face do aterro Ø")
    textos = [jm.avisos.item(i).text() for i in range(jm.avisos.count())]
    esperados = [f"{a.codigo} ({a.gravidade}): {a.mensagem}" for a in mc.avisos_de_muros(janela.projeto, ed,
                                                                                         {m.id: jm.resultado})]
    assert textos == (esperados or [textos[0]])
    assert janela._calculos_muro[m.id][1] is jm.resultado
    assert janela.registro.implementado("geotecnia.verificar")
    assert janela.registro.obter("geotecnia.verificar").rotulo == "Calcular muro"
    jm.close()
