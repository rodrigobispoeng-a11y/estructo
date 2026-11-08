"""F.2: catálogo de categorias semânticas, tipos de linha e estilos de texto do desenho de armação.

Oráculo: as tabelas 3.2, 3.3 e 4.1 de docs/desenho/PADRAO-DESENHO-ARMACAO.md (observações nos DXFs de exemplo)."""
import copy
import json

import pytest

from estructo.desenho import estilos_armacao as ea


def test_padrao_carrega_e_confere_com_a_especificacao():
    c = ea.padrao()
    assert len(c.categorias) == 20                       # 20 linhas na tabela 3.2
    assert c.nivel_tqs("arm.barra.rebatida") == 220      # 3.2 e confirmação da instalação (220 = linhas de ferro)
    assert c.nivel_tqs("arm.cota") == 221 and c.nivel_tqs("arm.titulo") == 222
    assert c.nivel_tqs("arm.multiplicador") == 202
    assert c.categoria("arm.barra.corte").niveis_tqs == (224, 226)
    assert c.categoria("arm.metadado").cor == -88        # camada desligada
    assert c.categoria("arm.eixo").linha == "EST_EIXO"
    assert c.tipo_linha("EST_TRACEJADA").padrao_mm == (10.0, -3.0)   # 3.3: 1,0/0,3 cm de papel (D-19)
    assert "Hipótese" in c.tipo_linha("EST_EIXO").nota and "vários" in c.categoria("arm.tela").nota
    assert c.tipo_linha("EST_TRACEJADA").tqs == "ESTILO_TQS_0001"
    assert c.estilo("texto.corrente").altura_mm == 2.0 and c.estilo("texto.titulo_corte").altura_mm == 3.4


@pytest.mark.parametrize("estilo, escala, altura_m", [
    # 4.1: altura no desenho ÷ escala = papel. 10/50 → 2,0 mm; 17/50 → 3,4 mm; 5/25 → 2,0 mm (alturas do DXF em cm)
    ("texto.corrente", 50, 0.10),
    ("texto.titulo_corte", 50, 0.17),
    ("texto.corrente", 25, 0.05),
    ("texto.multiplicador", 50, 0.20),
])
def test_altura_no_desenho(estilo, escala, altura_m):
    assert ea.padrao().estilo(estilo).altura_no_desenho_m(escala) == pytest.approx(altura_m)


def test_escala_invalida():
    with pytest.raises(ValueError):
        ea.padrao().estilo("texto.corrente").altura_no_desenho_m(0)


def _dados():
    return json.loads(ea.ARQUIVO_PADRAO.read_text(encoding="utf-8"))


@pytest.mark.parametrize("estragar, trecho", [
    (lambda d: d.update(versao=2), "versão"),
    (lambda d: d["categorias"].append(copy.deepcopy(d["categorias"][0])), "repetida"),
    (lambda d: d["categorias"][0].update(niveis_tqs=[300]), "0 a 255"),
    (lambda d: d["categorias"][0].update(cor=0), "cor ACI"),
    (lambda d: d["categorias"][0].update(linha="EST_NAO_EXISTE"), "tipo de linha desconhecido"),
    (lambda d: d["categorias"][0].update(chave="Barra"), "chave de categoria"),
    (lambda d: d["estilos_texto"][0].update(altura_mm=100), "entre 0,5 e 20 mm"),
    (lambda d: d["tipos_linha"][0].update(padrao_mm=[-1.0]), "traço positivo"),
    (lambda d: d["categorias"][0].pop("cor"), "campo ausente"),
    (lambda d: d["tipos_linha"][0].update(padrao_mm="12"), "campo ausente"),
    (lambda d: d["tipos_linha"][0].update(padrao_mm=[1.0, 0.3]), "sem espaço"),
    (lambda d: d.update(categorias=[c for c in d["categorias"] if c["chave"] != "arm.cota"]), "arm.cota"),
    (lambda d: d.update(estilos_texto=[]), "texto.corrente"),
])
def test_validacao(estragar, trecho):
    d = _dados()
    estragar(d)
    with pytest.raises(ea.CatalogoInvalido, match=trecho):
        ea.de_dados(d)


def test_arquivo_do_escritorio(tmp_path):
    d = _dados()
    d["estilos_texto"][0]["altura_mm"] = 2.5
    arq = tmp_path / "armacao-escritorio.json"
    arq.write_text(json.dumps(d), encoding="utf-8")
    assert ea.carregar(arq).estilo("texto.corrente").altura_mm == 2.5
    arq.write_text("{", encoding="utf-8")
    with pytest.raises(ea.CatalogoInvalido, match="JSON inválido"):
        ea.carregar(arq)
