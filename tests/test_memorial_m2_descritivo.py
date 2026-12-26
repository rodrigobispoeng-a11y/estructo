"""M.2 (28/11/2026): parte descritiva do memorial na ordem da referência do Eng. Rodrigo (memorial de pré-moldados
adaptado para concreto armado; a cópia fica em privado/REF-MEMORIAL, fora do repositório).

Oráculos à mão, sem o código:
- Pavimentos: Fundação (cota 0), Térreo (3), Tipo (cota 6, pé-direito 3, 4 repetições: 6, 9, 12, 15), Cobertura
  (18) → 7 pavimentos; altura total = 18 − 0 = 18,00 m.
- NBR 6118 8.2.8, αE = 1,0: C30: Eci = 5600·√30 = 30 672,5 MPa = 30,7 GPa; αi = 0,8 + 0,2·30/80 = 0,875 →
  Ecs = 26 838,4 MPa = 26,8 GPa. C35: Eci = 5600·√35 = 33 130,0 MPa = 33,1 GPa; αi = 0,8875 → Ecs = 29 402,9 MPa =
  29,4 GPa.
- NBR 7480 e 6118 8.3.5: CA-50 fyd = 500/1,15 = 434,8 MPa; CA-60 fyd = 600/1,15 = 521,7 MPa; Es = 210 GPa.
- Cargas na tela em tf: 1,0 kN/m² = 1/9,80665 = 0,10 tf/m² (2 lajes do Tipo); 9,80665 kN/m = 1,00 tf/m na viga.
- Peso específico 25 kN/m³ = 25/9,80665 = 2,55 tf/m³.
- 15.7.3: o critério de vigas mudado para 0,5 no edifício aparece como «0,5·Eci·Ic nas vigas» e na tabela de critérios
  alterados; pilares e lajes seguem o padrão 0,8 e 0,3.
"""
from __future__ import annotations

import re

import pytest

from estructo import memoria as me
from estructo.aplicacoes import memorial_descritivo as md
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo.modelo import elementos as el

KN_TF = 9.80665


def _caso():
    ed = Edificio("Ed. Teste", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Térreo"),
        Pavimento("Tipo", 6.0, 3.0, "Tipo", 4), Pavimento("Cobertura", 18.0, 3.0, "Cobertura")])
    ed.fck_pilares = 35.0
    ed.vento.v0 = 30.0
    proj = Projeto(edificios=[ed])
    proj.obra = Obra("Obra teste", autores=["A"])
    tipo = ed.pavimentos[2]
    for n in ("L1", "L2"):
        laje = el.Laje(n, contorno=[(0, 0), (4, 0), (4, 4), (0, 4)])
        laje.cargas.append(el.CargaAplicada(valor=1.0, descricao="revestimento"))
        tipo.lajes.append(laje)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)])
    v.cargas.append(el.CargaAplicada(valor=KN_TF, descricao="parede"))
    tipo.vigas.append(v)
    proj.criterios += [Criterio("inercia_vigas", 0.5, "edifício", ed.id),
                       Criterio("memorial_texto_execucao", "Concreto usinado.\nCura úmida por 7 dias.", "escritório")]
    return proj, ed


@pytest.fixture(scope="module")
def secoes():
    return md.secoes_descritivas(*_caso())


def _sec(secoes, titulo):
    return next(s for s in secoes if s.titulo == titulo)


def _tab(sec, k=0):
    return [b for b in sec.blocos if isinstance(b, me.Tabela)][k]


def _pares(sec, k=0):
    return dict([b for b in sec.blocos if isinstance(b, me.ChaveValor)][k].pares)


def test_ordem_da_referencia(secoes):
    # a de controle de qualidade não entra: o escritório não escreveu o texto
    assert [s.titulo for s in secoes] == [
        "Descrição do edifício", "Normas", "Materiais",
        "Estrutura de concreto e processo executivo", "Durabilidade e cobrimentos", "Ações",
        "Coeficientes e combinações", "Modelo estrutural e análise", "Estabilidade global", "Critérios de projeto"]
    texto = [b.texto for b in _sec(secoes, "Estrutura de concreto e processo executivo").blocos]
    assert texto == ["Concreto usinado.", "Cura úmida por 7 dias."]


def test_descricao_do_edificio(secoes):
    sec = _sec(secoes, "Descrição do edifício")
    p = _pares(sec)
    assert p["Número de pavimentos"].startswith("7 ") and p["Altura total"].startswith("18,00 m")
    assert p["Uso"] == "Residencial" and p["Programa"].startswith("Estructo, versão ")
    linhas = _tab(sec).linhas
    assert [l[0] for l in linhas] == ["Cobertura", "Tipo", "Térreo", "Fundação"]          # de cima para baixo
    assert linhas[1][2:] == ["4", "6,00", "3,00"]
    assert dict(map(tuple, _tab(sec, 1).linhas)) == {"Vigas": "1", "Lajes": "2"}


def test_materiais_com_modulos_8_2_8(secoes):
    sec = _sec(secoes, "Materiais")
    conc = {l[0]: l[1:] for l in _tab(sec, 0).linhas}            # uma tabela: fck do grupo com Eci e Ecs
    assert conc == {"Vigas e lajes": ["30", "30,7", "26,8"], "Pilares": ["35", "33,1", "29,4"],
                    "Fundações": ["30", "30,7", "26,8"]}
    aco = {l[0]: l[1:] for l in _tab(sec, 1).linhas}
    assert aco == {"CA-50": ["500", "434,8", "210"], "CA-60": ["600", "521,7", "210"]}


def test_acoes_em_tf(secoes):
    sec = _sec(secoes, "Ações")
    assert "2,55 tf/m³" in sec.blocos[0].texto
    linhas = _tab(sec).linhas
    assert ["Tipo", "Permanente", "revestimento", "0,10 tf/m²", "2"] in linhas
    assert ["Tipo", "Permanente", "parede", "1,00 tf/m", "1"] in linhas
    vento = _pares(sec)
    assert vento["Vento: velocidade básica V0"] == "30,0 m/s"
    assert vento["Casos de vento"].startswith("4 (90°, 270°, 0°, 180°)")
    assert not any(isinstance(b, me.ChaveValor) and "Empuxo de terra: método" in dict(b.pares) for b in sec.blocos)


def test_modelo_e_criterios_alterados(secoes):
    p = _pares(_sec(secoes, "Modelo estrutural e análise"))
    nlf = p["ELU, não linearidade física (NBR 6118 15.7.3)"]
    assert "0,8·Eci·Ic nos pilares" in nlf and "0,5·Eci·Ic nas vigas" in nlf and "0,3·Eci·Ic nas lajes" in nlf
    assert p["ELS, flecha limite (NBR 6118 13.3)"] == "vão / 250"
    assert p["ELU, não linearidade geométrica (NBR 6118 15.5.3)"].endswith("γz ≤ 1,10")
    linhas = _tab(_sec(secoes, "Critérios de projeto")).linhas
    assert [l[:2] for l in linhas] == [["Redução de rigidez: vigas", "0,5"]]           # o texto não é critério de cálculo
    assert linhas[0][2].startswith("edifício")


def test_sem_vento_e_introducao_gerada():
    proj, ed = _caso()
    ed.vento.v0 = 0.0
    sec = _sec(md.secoes_descritivas(proj, ed), "Ações")
    assert any(isinstance(b, me.Aviso) and "Vento não informado" in b.texto for b in sec.blocos)
    assert "concreto armado de Ed. Teste (obra Obra teste)." in md.introducao(proj, ed)
    proj.obra.nome = "Ed. Teste"                       # obra com o nome do edifício: não repete
    assert "concreto armado de Ed. Teste. O cálculo" in md.introducao(proj, ed)
    proj.criterios.append(Criterio("memorial_texto_introducao", "Texto do escritório.", "escritório"))
    assert md.introducao(proj, ed) == "Texto do escritório."


def test_pdf_traz_a_parte_descritiva(tmp_path):
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from tests.test_saida_folha_p7f import _conteudo_pdf
    proj, ed = _caso()
    folha = em.Folha("Memorial de cálculo", em.CONTEUDO_MEMORIAL, "A4")
    caminho = tmp_path / "m.pdf"
    mp.gerar_pdf(proj, ed, folha, [], caminho, mp.RESUMIDO)
    conteudo = re.sub(rb"\\([0-7]{3})", lambda x: bytes([int(x.group(1), 8)]), _conteudo_pdf(caminho))
    texto = conteudo.decode("cp1252", errors="replace")
    for trecho in ("3.1 Descrição do edifício", "3.3 Materiais", "3.4 Estrutura de concreto e processo executivo",
                   "3.6 Ações", "3.9 Estabilidade global", "3.10 Critérios de projeto", "Cura úmida por 7 dias.", "0,10 tf/m"):
        assert trecho in texto, trecho


def _relatorio():
    """Relatório de estabilidade montado à mão (os números são dados, não cálculo): dois casos de vento e duas
    combinações de ELU."""
    from estructo.analitico import estabilidade as es
    alfa = es.Alfa("V1", 18.0, 1000.0, 0.01, 1.0, 1.0e6, 0.512, 0.6, 7)
    casos = (es.LinhaEstabilidade("V1", 90.0, 1000.0, 10.0, 100.0, 8.0, 1.087, alfa, ()),
             es.LinhaEstabilidade("V2", 270.0, 1000.0, 10.0, 100.0, 8.0, None, None, ()))

    def comb(nome, favt):
        return es.LinhaCombinacao(nome, "", "V1", 90.0, 0.6, 0.84, 1.4, 1000.0, 10.0, 100.0, 8.0, (), 1.087, favt,
                                  1.12, 140.0, 12.0, None, 1.1, alfa, ())
    return es.RelatorioEstabilidade(casos, (comb("ELU3", 1.061), comb("ELU5", 1.074)), True, 1.1, ("ELU5", 1.12), ())


def test_estabilidade_global_15_5():
    proj, ed = _caso()
    sec = md.estabilidade_global(_relatorio())
    p = _pares(sec)
    assert p["Limite de nós fixos (critério)"] == "γz ≤ 1,10"
    assert p["Maior γz das combinações de ELU"] == "1,120 (ELU5)"
    assert p["Classificação"].startswith("estrutura de nós móveis")          # 1,120 > 1,10
    assert p["Maior FAVt"] == "1,074 (ELU5, V1)"
    assert _tab(sec).linhas == [["V1", "90", "1,087", "0,512", "0,60"], ["V2", "270", "—", "—", "—"]]
    sem = md.estabilidade_global(None)
    assert isinstance(sem.blocos[0], me.Aviso) and "não calculada" in sem.blocos[0].texto
    secoes = md.secoes_descritivas(proj, ed, _relatorio())
    assert _sec(secoes, "Estabilidade global").blocos[0].pares == sec.blocos[0].pares
