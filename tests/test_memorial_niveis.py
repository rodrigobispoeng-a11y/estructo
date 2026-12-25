"""Níveis de informação do memorial (pedido do Eng. Rodrigo, 28/11/2026: «uma opção que permita escolher o nível de
informações: básico, intermediário, completo»; antes: «veja o que dá pra simplificar nos memoriais»).

- Básico: sem a memória por elemento (o antigo Resumido).
- Intermediário: sem repetição. Seção igual a uma anterior do mesmo elemento vira uma linha «igual a» no fim; as
  disposições construtivas que atendem viram uma linha; cada passo de todos os lances do pilar (dados, esbeltez, flexão, armadura,
  cortante) e a flexão e a flecha da viga saem numa tabela cada, uma linha por lance ou seção; o passo que não atende
  abre embaixo com a conta e a condição. O número do passo que não atende é o mesmo nos três níveis.
- Completo: o passo a passo inteiro (o antigo Detalhado).
"""
from __future__ import annotations

import re

import pytest

from estructo import memoria as me
from estructo.desenho import memorial_pdf as mp
from estructo.modelo import emissao as em
from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.memoria_pilar import memoria_do_pilar
from estructo.pilares.processamento import LanceProcessado, PilarProcessado


def _texto(caminho) -> str:
    from tests.test_saida_folha_p7f import _conteudo_pdf
    conteudo = re.sub(rb"\\([0-7]{3})", lambda x: bytes([int(x.group(1), 8)]), _conteudo_pdf(caminho))
    return conteudo.decode("cp1252", errors="replace").replace("\\(", "(").replace("\\)", ")")


def _paginas(caminho) -> int:
    return caminho.read_bytes().count(b"/Type /Page\n")


def _pilar_dois_lances(vx=20.0):
    """Dois lances iguais (mesma seção, mesmos esforços): o segundo repete dimensões mínimas e esbeltez do primeiro."""
    r = calcular(DadosPilar(b=0.20, h=0.50, comprimento=3.0, le_x=3.0, le_y=3.0, fck=30.0, cobrimento=0.03, n=1200.0,
                            mx_topo=20.0, my_topo=10.0, vx=vx, vy=30.0))
    lances = [LanceProcessado("T", "Térreo", 0.0, 3.0, 0.20, 0.50, [], r),
              LanceProcessado("1", "Tipo", 3.0, 6.0, 0.20, 0.50, [], r)]
    return memoria_do_pilar(PilarProcessado("p1", "P1", lances), fck=30.0, cobrimento=0.03)


def _gerar(tmp_path, memorias, nivel, nome):
    from tests.test_memorial_p9e_p9f import _com_elementos
    projeto, e, _, _ = _com_elementos()
    caminho = tmp_path / f"{nome}.pdf"
    mp.gerar_pdf(projeto, e, em.Folha("Memorial", em.CONTEUDO_MEMORIAL, "A4"), memorias, caminho, nivel)
    return caminho


def test_nomes_dos_niveis():
    assert mp.NIVEIS == ("Básico", "Intermediário", "Completo")
    assert mp.nivel_valido("Resumido") == "Básico" and mp.nivel_valido("Detalhado") == "Completo"
    assert mp.nivel_valido("Intermediário") == "Intermediário" and mp.nivel_valido("?") == "Intermediário"
    assert mp._numeradas("Básico").count("Memória por elemento") == 0
    assert mp._numeradas("Intermediário").count("Memória por elemento") == 1


def test_enxuto_junta_construtivas_e_omite_detalhe():
    ok = me.Verificacao("Bitola mínima", 10.0, 10.0, "mm", "NBR 6118:2023, 18.4.2.1", me.ATENDE, construtiva=True)
    esp = me.Verificacao("Espaçamento", 1.0, 2.0, "mm", "NBR 6118:2023, 18.4.2.2", me.ATENDE, construtiva=True)
    falha = me.Verificacao("Espaçamento máximo", 3.0, 2.0, "mm", "NBR 6118:2023, 18.4.2.2", me.NAO_ATENDE,
                           construtiva=True)
    leve = me.Verificacao("Torção", 0.01, 1.0, "", "NBR 6118:2023, 17.7.2.2", me.ATENDE, detalhe=True)
    so_completo = me.Paragrafo("tabela de arranjos", completo=True)
    saida = mp._enxuto([ok, esp, falha, leve, so_completo])
    assert saida[0] is falha                                    # o que não atende fica inteiro
    linha = saida[1]
    assert (linha.nome, linha.situacao) == ("Disposições construtivas", me.ATENDE)
    assert linha.calculo == "atendem: bitola mínima; espaçamento" and "18.4.2.1, 18.4.2.2" in linha.referencia
    assert len(saida) == 2


def test_pilar_intermediario_sem_repeticao(tmp_path):
    m = _pilar_dois_lances(vx=600.0)                            # biela em x NÃO ATENDE nos dois lances
    falhas = [k for k, _t, _v in m.falhas()]
    completo = _gerar(tmp_path, [m], mp.COMPLETO, "c")
    inter = _gerar(tmp_path, [m], mp.INTERMEDIARIO, "i")
    basico = _gerar(tmp_path, [m], mp.BASICO, "b")
    tc, ti, tb = _texto(completo), _texto(inter), _texto(basico)
    # o mesmo número do passo que não atende nos dois níveis com memória por elemento
    for k in falhas:
        assert f"item 4.1.{k}," in tc and f"item 4.1.{k}," in ti
    # o segundo lance repete as dimensões mínimas do primeiro; os passos dos dois lances saem em tabelas
    # RE.3: as dimensões mínimas numa linha com os dois itens; dados e esbeltez dos lances na mesma tabela
    assert "4.1.2 e 4.1.10 Dimensões mínimas e " in ti and "igual a" not in tc
    for titulo in ("4.1.1 e 4.1.9 Dados do lance; esbeltez", "4.1.3 e 4.1.11 (esbeltez", "4.1.5 e 4.1.13 Flexão composta",
                   "4.1.6 e 4.1.14 Armadura longitudinal", "4.1.8 e 4.1.16 Força cortante"):
        assert titulo in ti, titulo
    assert "4.1.8 Compressão da biela" in ti and "4.1.16 Compressão da biela" in ti
    # disposições construtivas numa linha; solicitações só no completo
    assert "Bitola mínima das" not in ti
    assert "Bitola mínima das" in tc
    assert "solicitações de cálculo" in tc and "solicitações de cálculo" not in ti
    # o passo que não atende abre com a condição
    assert "Condição: VSd " in ti
    assert "Memória por elemento" not in tb and "Passos que não atendem" in tb
    assert _paginas(basico) < _paginas(inter) < _paginas(completo)


def test_viga_intermediario_em_tabelas(tmp_path):
    import sys
    sys.path.insert(0, "tests")
    from test_memorial_m3_vigas import _memoria
    *_, m = _memoria(150.0)
    ti = _texto(_gerar(tmp_path, [m], mp.INTERMEDIARIO, "v"))
    # flexão: seções 2 a 4 numa tabela; flecha: seção 6; os que não atendem abrem com o número
    assert "4.1.2 a 4.1.4 Flexão (17.2.2 e 17.3.5.2)" in ti and "4.1.6 Flecha (17.3.2.1 e 13.3)" in ti
    assert "4.1.2 Armadura longitudinal" in ti and "4.1.6 Flecha (aceitabilidade" in ti
    assert "item 4.1.2," in ti and "item 4.1.5," in ti and "item 4.1.6," in ti


def test_normas_e_conclusao_uma_vez(tmp_path):
    t = _texto(_gerar(tmp_path, [_pilar_dois_lances()], mp.INTERMEDIARIO, "n"))
    assert "NBR 8681:2003: Ações e segurança" not in t        # a lista das referências não se repete
    assert "Normas de referência: ver 3.2." in t
    assert "Ver 5. Conclusão condicionada e pendências." in t
    assert t.count("Todos os elementos do memorial atendem") == 1


@pytest.mark.parametrize("nivel", ["Básico", "Intermediário", "Completo"])
def test_criterio_aceita_os_tres(nivel):
    from estructo import criterios as cr
    assert cr.POR_CHAVE["memorial_nivel"].valido(nivel)


def test_tabela_da_armadura_usa_os_limites_da_norma():
    """A linha do lance na tabela do Intermediário traz As,mín (o solicitante de As ≥ As,mín, 17.3.5.3.1) e As,máx
    (o resistente, 17.3.5.3.2), não o As adotado repetido."""
    m = _pilar_dois_lances()
    for sec in m.secoes:
        if "armadura longitudinal" not in sec.titulo:
            continue
        vs = {b.referencia.rsplit(", ", 1)[1]: b for b in sec.blocos if isinstance(b, me.Verificacao)}
        linha = sec.resumo[1]
        assert linha[3] == f"{vs['17.3.5.3.1'].solicitante:.2f}".replace(".", ",")
        assert linha[4] == f"{vs['17.3.5.3.2'].resistente:.2f}".replace(".", ",")
        assert linha[3] != linha[2]
