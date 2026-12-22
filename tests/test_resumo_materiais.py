"""R.6 (29/11/2026): resumo de materiais com as cordoalhas de protensão por tipo e diâmetro e o custo estimado.

Oráculo à mão, com o edifício de `test_quantitativos_planta._edificio` (concreto conferido lá, todo na planta do
Tipo: pilar 0,270 m³, viga 0,33950 e laje 2,35656), o Tipo repetido 2 vezes e os pilares em C40:
- concreto por classe: C40 = 0,270 × 2 = 0,540 m³; C30 = (0,33950 + 2,35656) × 2 = 5,39212 m³.
- Viga protendida A no Tipo (2 repetições), detalhe valendo 2 vigas iguais, uma linha de tabela Ø12,7 com 120,0 m de
  cordoalha, 2 ativas e 2 passivas, massa 0,890 kgf/m (D-533): vezes 2 × 2 = 4 → 480,0 m; peso 480 × 0,890 = 427,2 kg;
  + 4 % (resumo de protensão do TQS) = 444,288 kg; 8 ativas e 8 passivas.
- Viga protendida B na Cobertura, Ø15,2 com 50,0 m, 1 ativa e 1 passiva, massa 1,102 kg/m (NBR 7483:2021, tabela 2,
  CP190 RB 15,2): peso 55,1 kg; + 4 % = 57,304 kg.
- Total de cordoalhas = 444,288 + 57,304 = 501,592 kg; custo a 35 R$/kg = 17.555,72 R$; ancoragens 9 ativas a
  150 R$ e 9 passivas a 90 R$ = 1.350 + 810 = 2.160 R$.
- Por piso (modelo do RESDES, valores de UM piso do Tipo ×2): vigas 0,3395 m³ («0,34»), lajes 2,35656 m³ («2,36»),
  pilares 0,270 m³ («0,27») com fck 40; cordoalhas das vigas 444,288 / 2 = 222,144 kg («222»).
- Por peça: o detalhe A chama-se «V1=V2» e reparte as cordoalhas: V1 = 222,144 kg, com o concreto 0,3395 × 2 =
  0,679 m³; V2 não existe no modelo (linha só com a cordoalha); P1 pela prumada: 0,540 m³.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import consumo as co
from estructo import relatorios_resultados as rr
from tests.test_quantitativos_planta import _edificio


def _linha(total, diametro, massa, ativas, passivas):
    return {"cabo": "C1", "cordoalhas": 4, "diametro": diametro, "quantidade": 1, "unitario": total / 4,
            "total": total, "ativas": ativas, "passivas": passivas, "intermediarias": 0, "along_ini": 50,
            "along_fim": 0, "massa_linear": massa}


def _protendido(monkeypatch):
    e, tipo = _edificio()
    tipo.repeticoes = 2
    e.fck_pilares = 40.0
    cob = next(p for p in e.pavimentos if p.nome == "Cobertura")
    e.documentos = [
        NS(tipo="armadura_viga", pavimento_id=tipo.id, multiplicador=2, nome="V1=V2",
           aplicacao={"protensao": {"tabela": [_linha(120.0, 12.7, 0.890, 2, 2)]}}),
        NS(tipo="armadura_viga", pavimento_id=cob.id, multiplicador=1, nome="V9",
           aplicacao={"protensao": {"tabela": [_linha(50.0, 15.2, 1.102, 1, 1)]}}),
        NS(tipo="armadura_viga", pavimento_id=tipo.id, nome="V1", aplicacao={}),          # viga comum: sem cordoalha
    ]
    monkeypatch.setattr(co, "_peso_do_documento", lambda d: 0.0)
    return e, tipo, cob


def test_cordoalhas_por_tipo_e_diametro_contra_a_conta_a_mao(monkeypatch):
    e, tipo, cob = _protendido(monkeypatch)
    c = co.consumo_do_edificio(e)
    assert [(k.diametro, k.massa_linear) for k in c.cordoalhas] == [(12.7, 0.890), (15.2, 1.102)]
    a, b = c.cordoalhas
    assert a.comprimento == pytest.approx(480.0) and a.peso == pytest.approx(427.2)
    assert a.peso_acrescido == pytest.approx(444.288) and (a.ativas, a.passivas) == (8, 8)
    assert b.peso == pytest.approx(55.1) and b.peso_acrescido == pytest.approx(57.304)
    assert c.cordoalha == pytest.approx(501.592)
    por_pav = {p.nome: p.cordoalha for p in c.pavimentos}
    assert por_pav["Tipo"] == pytest.approx(444.288) and por_pav["Cobertura"] == pytest.approx(57.304)
    assert por_pav["Térreo"] == 0.0


def test_concreto_por_classe(monkeypatch):
    e, _tipo, _cob = _protendido(monkeypatch)
    c = co.consumo_do_edificio(e)
    assert c.concreto_por_fck() == {30.0: pytest.approx(5.39212, abs=1e-6), 40.0: pytest.approx(0.540, abs=1e-6)}


def test_custo_das_cordoalhas():
    p = co.Precos(650.0, 120.0, 11.0, 35.0, 150.0, 90.0)
    c = co.custo(0.0, 0.0, 0.0, p, 501.592, 9, 9)
    assert c["Cordoalhas"] == pytest.approx(17555.72) and c["Ancoragens"] == pytest.approx(2160.0)
    assert "Cordoalhas" not in co.custo(1.0, 1.0, 1.0, p)        # sem protensão: só os três materiais


def test_preco_da_cordoalha_vem_dos_criterios():
    from estructo.modelo import Criterio, Projeto
    e, _t = _edificio()
    p = co.precos_do_projeto(Projeto(edificios=[e]), e)
    assert (p.cordoalha, p.ancoragem_ativa, p.ancoragem_passiva) == (15.0, 150.0, 90.0)   # hipóteses de partida
    pr = Projeto(edificios=[e], criterios=[Criterio("custo_cordoalha", 28.0, escopo="escritório")])
    assert co.precos_do_projeto(pr, e).cordoalha == 28.0


def test_pagina_do_resumo_de_materiais(monkeypatch):
    from estructo.modelo import Projeto
    e, _tipo, _cob = _protendido(monkeypatch)
    pr = Projeto(edificios=[e])
    from estructo.modelo import Criterio
    pr.criterios = [Criterio("custo_cordoalha", 35.0, escopo="escritório")]
    ctx = rr.Contexto(e, None, projeto=pr)
    html = rr.pagina("materiais", ctx)                        # sem processamento: o consumo não depende dele
    assert "Resumo de plantas e materiais" in html and "Cordoalhas de protensão" in html
    assert "CP190 RB" in html and "12,7" in html and "15,2" in html
    assert "444,3" in html and "57,3" in html and "501,6" in html           # peso + 4 % por diâmetro e total
    assert "C40" in html and "C30" in html and "Concreto por classe" in html
    assert "Cordoalhas" in html and "R$ 35/kg" in html and "R$ 17.556" in html   # custo estimado
    assert "9 × R$ 150 + 9 × R$ 90" in html and "R$ 2.160" in html              # ancoragens por unidade
    assert "acao:precos/" in html and "Resumo do consumo e taxas" in html
    assert rr.trilha("materiais", ctx)[-1] == ("Resumo de plantas e materiais", None)


def test_resumo_estrutural_mostra_as_cordoalhas(monkeypatch):
    e, _tipo, _cob = _protendido(monkeypatch)
    html = rr._consumo_html(e, co.Precos(650.0, 120.0, 11.0, 35.0))
    assert "Cordoalhas de protensão (kg)" in html and "502" in html and "Taxa de cordoalhas (kg/m²)" in html


def test_sem_protensao_a_pagina_avisa(monkeypatch):
    e, _t = _edificio()
    monkeypatch.setattr(co, "_peso_do_documento", lambda d: 0.0)
    html = rr.pagina("materiais", rr.Contexto(e, None))
    assert "Nenhuma viga protendida detalhada" in html and "Sem detalhes de armadura" in html


def test_tabela_por_piso_como_o_resdes(monkeypatch):
    from estructo import resumo_materiais as rm
    e, _tipo, _cob = _protendido(monkeypatch)
    html = rm._por_piso_html(co.consumo_do_edificio(e))
    assert "Resumo de materiais por piso" in html and "(×2; valores de um piso)" in html
    tipo = html[html.index("<h3>Tipo"):html.index("<h3>Térreo")]
    assert "0,34" in tipo and "2,36" in tipo and "0,27" in tipo and ">222<" in tipo and ">40<" in tipo
    assert "Totais" in tipo and "MPa" in tipo


def test_materiais_por_peca(monkeypatch):
    e, _tipo, _cob = _protendido(monkeypatch)
    pecas = {(x.grupo, x.nome): x for x in co.consumo_por_elemento(e)}
    v1 = pecas[("Vigas", "V1")]
    assert v1.concreto == pytest.approx(0.679, abs=1e-6) and v1.cordoalha == pytest.approx(222.144)
    assert v1.pavimento == "Tipo" and v1.detalhado
    v2 = pecas[("Vigas", "V2")]
    assert v2.concreto == 0.0 and v2.cordoalha == pytest.approx(222.144)
    assert pecas[("Pilares", "P1")].concreto == pytest.approx(0.540, abs=1e-6)
    assert pecas[("Pilares", "P1")].pavimento == "Prumada"
    assert pecas[("Vigas", "V9")].cordoalha == pytest.approx(57.304)
    html = rr.pagina("materiais", rr.Contexto(e, None))
    assert "Materiais por peça" in html and "0,679" in html


def test_precos_gravados_pelo_dialogo(qtbot):
    """Preços pela janela de Relatórios (29/11/2026): o escopo do edifício grava só o que difere do escritório; o
    do escritório substitui a sobrescrita anterior."""
    from estructo.modelo import Criterio, Projeto
    from estructo_ui.janelas.precos_materiais import DialogoPrecos, criterios_com_precos
    e, _t = _edificio()
    pr = Projeto(edificios=[e], criterios=[Criterio("custo_aco", 9.5, escopo="escritório")])
    d = DialogoPrecos(pr, e)
    qtbot.addWidget(d)
    assert d.campos["custo_aco"].value() == 9.5 and d.campos["custo_cordoalha"].value() == 15.0
    d.campos["custo_cordoalha"].setValue(18.0)
    novos = d.criterios()                               # padrão: só este edifício
    assert [(c.chave, c.valor, c.escopo, c.alvo) for c in novos] == [
        ("custo_aco", 9.5, "escritório", ""), ("custo_cordoalha", 18.0, "edifício", e.id)]
    novos = criterios_com_precos(pr, e, {"custo_aco": 12.0}, "escritório")
    assert [(c.chave, c.valor) for c in novos] == [("custo_aco", 12.0)]
    pr.criterios = d.criterios()
    assert co.precos_do_projeto(pr, e).cordoalha == 18.0


def test_carbono_incorporado_contra_a_conta_a_mao(monkeypatch):
    """R.6c (05/12/2026): carbono incorporado por pavimento e insumo, como o RESDES do TQS. Fatores de fábrica
    (hipótese D-1130; ICE v3.0 pela Tabela 2 de Orr et al., The Structural Engineer, jul/2020, p. 24, com 2400 kg/m³
    da NBR 6118, 8.2.2): concreto até C32 = 0,120 × 2400 = 288 kgCO2e/m³; acima de C32 = 0,138 × 2400 = 331,2;
    aço e cordoalha 1,99 kgCO2e/kg. Conta à mão no edifício de `_protendido` (aço dos detalhes = 0):
    - C30: 5,39212 m³ × 288 = 1552,93056; C40 (pilares): 0,540 × 331,2 = 178,848 → concreto 1731,77856 kgCO2e;
    - cordoalhas: 501,592 kg × 1,99 = 998,16808 kgCO2e;
    - total 2729,94664 kgCO2e = 2,73 tCO2e."""
    from estructo.modelo import Criterio, Projeto
    e, tipo, _cob = _protendido(monkeypatch)
    f = co.fatores_carbono_do_projeto(Projeto(edificios=[e]), e)
    assert (f.concreto_ate_c32, f.concreto_acima_c32, f.aco, f.cordoalha) == (288.0, 331.2, 1.99, 1.99)
    linhas, prumadas = co.carbono(co.consumo_do_edificio(e), f)
    assert prumadas == 0.0
    assert sum(x.concreto for x in linhas) == pytest.approx(1731.77856, rel=1e-9)
    assert sum(x.cordoalha for x in linhas) == pytest.approx(998.16808, rel=1e-9)
    assert sum(x.total for x in linhas) == pytest.approx(2729.94664, rel=1e-9)
    pr = Projeto(edificios=[e])
    html = rr.pagina("materiais", rr.Contexto(e, None, projeto=pr))
    assert "Carbono incorporado na estrutura" in html and "<b>2,73</b>" in html and "HIPÓTESE" in html
    pr.criterios = [Criterio("carbono_cordoalha", 0.0, escopo="escritório")]       # fator do usuário vale
    html = rr.pagina("materiais", rr.Contexto(e, None, projeto=pr))
    assert "<b>1,73</b>" in html


def test_fatores_de_carbono_no_dialogo_de_precos(qtbot):
    from estructo.modelo import Projeto
    from estructo_ui.janelas.precos_materiais import DialogoPrecos
    e, _t = _edificio()
    d = DialogoPrecos(Projeto(edificios=[e]), e)
    qtbot.addWidget(d)
    assert d.campos["carbono_aco"].value() == 1.99 and d.campos["carbono_concreto_ate_c32"].value() == 288.0
    d.campos["carbono_aco"].setValue(0.9)
    assert ("carbono_aco", 0.9) in [(c.chave, c.valor) for c in d.criterios()]
