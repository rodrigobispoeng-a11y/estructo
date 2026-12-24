"""VI.1: relatório de cobertura normativa (plano de validação independente, camada C1 e seção 6).

Oráculo: os textos de entrada são escritos aqui e o resultado esperado de cada um foi lido à mão (norma, item, edição);
os casos vêm das formas de citação que o código do Estructo usa de fato.
"""
from __future__ import annotations

import io
import textwrap

import pytest

from tools.validacao import cobertura_normativa as cn


@pytest.mark.parametrize("texto, esperado", [
    ("Ecs (NBR 6118:2023 8.2.8; ...)", [("NBR 6118", "8.2.8", "2023")]),
    ("(NBR 6118:2023, 11.8.2.4 e tabela 11.2; D-215)",
     [("NBR 6118", "11.8.2.4", "2023"), ("NBR 6118", "tabela 11.2", "2023")]),
    ("NBR 8681:2003 5.1.3 e 5.1.5;", [("NBR 8681", "5.1.3", "2003"), ("NBR 8681", "5.1.5", "2003")]),
    ("mesa (NBR 6118, item 14.6.2.2, D-53)", [("NBR 6118", "14.6.2.2", None)]),
    ("NBR 6118:2026, 8.2.2: 25 kN/m³", [("NBR 6118", "8.2.2", "2026")]),
    ("pesos (NBR 6120:2019, Tabela 14)", []),          # tabela sem ponto: genérica (não é item numerado)
    ("NBR6118:2014, itens 17.3.5.2, 17.3.5.3 e 18.3.2", [("NBR 6118", "17.3.5.2", "2014"),
                                                         ("NBR 6118", "17.3.5.3", "2014"),
                                                         ("NBR 6118", "18.3.2", "2014")]),
])
def test_citacoes_com_item(texto, esperado):
    com_item, _ = cn.citacoes_no_texto(texto)
    assert [(c.norma, c.item, c.edicao) for c in com_item] == esperado


@pytest.mark.parametrize("texto", ["NBR 6122:2022 (fundações)", "a NBR 6118 reduz a rigidez",
                                   "NBR 11682:2009 (FS mínimos)"])
def test_citacao_sem_item_e_generica(texto):
    com_item, genericas = cn.citacoes_no_texto(texto)
    assert com_item == [] and len(genericas) == 1


def test_duas_normas_na_mesma_linha():
    com_item, _ = cn.citacoes_no_texto("(NBR 8681:2003, 5.1.3.3; NBR 6118:2023, 11.8.2.4)")
    assert [(c.norma, c.item) for c in com_item] == [("NBR 8681", "5.1.3.3"), ("NBR 6118", "11.8.2.4")]


def test_fichas_pelo_titulo_de_nivel_2():
    texto = textwrap.dedent("""\
        # NBR 6118
        ## 11.3.3.4.3 — Momento mínimo
        texto
        ### 11.3.3.4.3 a) não é ficha (nível 3)
        ## Tabela 11.2 — combinações
        ## Observações gerais
        """)
    fichas = cn.fichas_no_texto(texto, "NBR 6118")
    assert [(f.norma, f.item) for f in fichas] == [("NBR 6118", "11.3.3.4.3"), ("NBR 6118", "tabela 11.2")]


def test_marcador_norma_nos_testes_pela_arvore_sintatica():
    texto = textwrap.dedent('''\
        import pytest
        pytestmark = [pytest.mark.norma("NBR 8681", "5.1.3")]

        @pytest.mark.norma("NBR 6118", "11.3.3.4.3", fronteira=True)
        def test_a():
            pass

        @pytest.mark.norma(norma="NBR6118:2023", item="Tabela 11.2")
        def test_b():
            pass

        class TestC:
            @pytest.mark.norma("NBR 6122", "7.6.2", fronteira=True)
            def test_d(self):
                pass

        def ajuda():   # não é teste
            pass
        ''')
    t = cn.testes_no_texto(texto, "tests/test_x.py")
    assert [(x.norma, x.item, x.fronteira, x.teste) for x in t] == [
        ("NBR 8681", "5.1.3", False, "tests/test_x.py"),
        ("NBR 6118", "11.3.3.4.3", True, "tests/test_x.py::test_a"),
        ("NBR 6118", "tabela 11.2", False, "tests/test_x.py::test_b"),
        ("NBR 6122", "7.6.2", True, "tests/test_x.py::TestC::test_d"),
    ]


def _arvore(tmp_path):
    (tmp_path / "estructo").mkdir()
    (tmp_path / "estructo" / "pilar.py").write_text(
        "# M1d,mín (NBR 6118:2023, 11.3.3.4.3)\n# λ1 (NBR 6118, 15.8.2)\n# NBR 6118, 15.8.2 de novo\n"
        "# NBR 8681:2003 5.1.3\n# NBR 6122:2022 genérica\n", encoding="utf-8")
    fichas = tmp_path / "docs" / "validacao" / "matriz-normativa"
    fichas.mkdir(parents=True)
    (fichas / "README.md").write_text("## 99.9 não é ficha (README)\n", encoding="utf-8")
    (fichas / "NBR-6118.md").write_text("## 11.3.3.4.3 — M1d,mín\n## 15.8.2 — λ1\n## 17.2.2 — só nos testes\n",
                                        encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_p.py").write_text(
        "import pytest\n@pytest.mark.norma('NBR 6118', '11.3.3.4.3', fronteira=True)\ndef test_f():\n    pass\n"
        "@pytest.mark.norma('NBR 6118', '15.8.2')\ndef test_g():\n    pass\n", encoding="utf-8")


def test_lacunas_numa_arvore_sintetica(tmp_path):
    _arvore(tmp_path)
    rel = cn.montar(tmp_path)
    citados = rel.itens_citados()
    assert list(citados) == [("NBR 6118", "11.3.3.4.3"), ("NBR 6118", "15.8.2"), ("NBR 8681", "5.1.3")]
    assert len(citados[("NBR 6118", "15.8.2")]) == 2
    assert len(rel.genericas) == 1
    assert rel.lacunas_sem_ficha() == [("NBR 8681", "5.1.3")]
    # 15.8.2 tem teste, mas não de fronteira; 17.2.2 nem teste tem
    assert rel.lacunas_sem_fronteira() == [("NBR 6118", "15.8.2"), ("NBR 6118", "17.2.2")]
    assert rel.fichas_sem_citacao() == [("NBR 6118", "17.2.2")]
    resumo = {r["norma"]: r for r in rel.resumo_por_norma()}
    assert resumo["NBR 6118"] == {"norma": "NBR 6118", "citacoes": 3, "genericas": 0, "itens": 2, "com_ficha": 2,
                                  "com_fronteira": 1}
    assert resumo["NBR 6122"]["genericas"] == 1 and resumo["NBR 6122"]["itens"] == 0
    md = cn.markdown(rel)
    assert md == cn.markdown(cn.montar(tmp_path))          # determinístico
    assert "| NBR 6118 | 11.3.3.4.3 | 2023 | 1 | ✓ | ✓ |" in md
    assert "- NBR 6118, 17.2.2" in md


def test_relatorio_do_repositorio_roda_e_acha_a_nbr_6118():
    rel = cn.montar()
    resumo = {r["norma"]: r for r in rel.resumo_por_norma()}
    assert resumo["NBR 6118"]["itens"] > 50
    assert ("NBR 6118", "14.6.2.2") in rel.itens_citados()    # mesa colaborante, citada nas vigas


def test_resumo_sai_no_console_cp1252_do_runner(monkeypatch, tmp_path):
    """D-2750: no Windows o console do runner é cp1252, sem a seta do resumo; o passo do relatório caía toda noite."""
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr("sys.stdout", console)
    monkeypatch.setattr(cn, "montar", lambda raiz: cn.Relatorio())
    assert cn.main(["--saida", str(tmp_path / "r.md")]) == 0
    assert (tmp_path / "r.md").exists()


@pytest.mark.parametrize("arquivo", [".github/workflows/validacao-longa.yml", "tools/validacao/rodada_longa.cmd"])
def test_rodada_longa_nao_usa_o_limite_de_10_min_por_teste(arquivo):
    """D-2750: com o faulthandler_timeout de 600 s do pytest.ini, as propriedades de mais de 10 min derrubavam os
    processos. A linha do pytest da rodada longa tem de trazer o próprio limite, maior que o do pytest.ini."""
    import re
    linhas = [l for l in (cn.RAIZ / arquivo).read_text(encoding="utf-8").splitlines()
              if "-m pytest" in l and "--hypothesis-profile=longa" in l]
    assert len(linhas) == 1
    m = re.search(r"-o faulthandler_timeout=(\d+)", linhas[0])
    assert m and int(m.group(1)) > 600
