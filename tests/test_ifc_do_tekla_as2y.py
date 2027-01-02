"""AS.2y: o IFC do Tekla Structures detalhado: parafusos, furos, soldas, cada ligação diferente, as fachadas, as perspectivas e a lista no fim. O arquivo é
sintético (`ifc_tekla_sintetico`) e os oráculos são contas de mão com as medidas dele."""
from __future__ import annotations

import ifc_metalico_sintetico as si
import ifc_tekla_sintetico as tk
import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_ligacoes_lidas as ll
from estructo.bim import leitura_aco_ifc as la
from estructo.bim import tekla_ifc
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import gerar_folhas as gf
from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_detalhadas as pd


@pytest.fixture(scope="module")
def lido(tmp_path_factory):
    c = tmp_path_factory.mktemp("ifc") / "tekla.ifc"
    tk.gravar(c)
    return la.edificio(str(c), "Galpão", nivel=0.0)


@pytest.fixture(scope="module")
def obra(lido):
    return md.montar(lido[0])


@pytest.fixture(scope="module")
def desenhado(lido):
    e, _ = lido
    p = Projeto(obra=Obra("Teste", autores=["Autor"]), edificios=[e])
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    return p, e, g


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def _peca(e, marca):
    return next(p for p in e.detalhamentos_metalicos[0].pecas if p.marca == marca)


@pytest.mark.parametrize(("do_tekla", "no_programa"), [
    ("C200X75X20X2", "Ue 200 × 75 × 20 × 2,00"), ("L50X1.9", "L 50 × 50 × 1,90"), ("L63.5X63.5X3.04", "L 63,5 × 63,5 × 3,04"), ("BARRA.RED.6.35", 'Ø 1/4"')])
def test_nome_do_perfil(do_tekla, no_programa):
    assert tekla_ifc.perfil(do_tekla) == no_programa


def test_marcas_acos_e_nomes(lido):
    e, _ = lido
    pecas = e.detalhamentos_metalicos[0].pecas
    assert {(p.marca, len(p.lugares)) for p in pecas} == {("PM.1", 2), ("PM.2", 2), ("VM.1", 2), ("TÇ.1", 1), ("CV.1", 1)}
    assert {p.partes[0].aco for p in pecas if p.marca in ("PM.1", "PM.2", "VM.1")} == {"ASTM A572 Gr. 50"}
    assert (_peca(e, "TÇ.1").nome, _peca(e, "CV.1").nome, _peca(e, "VM.1").nome) == ("Terça", "Contravento", "Viga")


def test_parafusos_e_furos_saem_dos_cilindros(lido):
    e, _ = lido
    d = e.detalhamentos_metalicos[0]
    # 2 por ponta de viga, 2 vigas; e 1 por cruzamento da terça
    assert {(b.diametro, b.comprimento, b.classe) for b in d.parafusos} == {('1/2"', '1 1/4"', "ASTM A307")}
    assert sum(len(b.lugares) for b in d.parafusos) == 2 * 2 * 2 + 2
    chapa = next(x for x in _peca(e, "PM.1").partes if len(x.furos) == 2)
    assert {f[6] for f in chapa.furos} == {tk.FURO}
    furos = px.chapa(chapa).furos
    assert abs(np.subtract(*[f[:2] for f in furos])).tolist() in (pytest.approx([100.0, 0.0]), pytest.approx([0.0, 100.0]))          # ±50 mm do eixo da viga
    viga = _peca(e, "VM.1").partes[0]
    # 50 mm da ponta: 60 da face da mesa menos a folga de 10; e o da terça a 40 do meio do vão
    comprimento = tk.VAO - si.H - 2 * tk.FOLGA
    assert sorted(f[0] for f in viga.furos) == pytest.approx([50, 50, comprimento / 2 + 40, comprimento - 50, comprimento - 50])
    assert all(f[6] == tk.FURO for p in d.pecas for x in p.partes for f in x.furos)         # a haste do parafuso não é furo


def test_soldas_com_a_perna_e_os_lados(lido):
    e, _ = lido
    assert [s[2:] for s in _peca(e, "PM.1").soldas] == [(tk.PERNA, 2, 1, 290, True), (tk.PERNA, 2, 1, 160, True)]


def test_a_barra_dobrada_tem_o_comprimento_de_corte(lido, desenhado):
    e, _ = lido
    parte = _peca(e, "CV.1").partes[0]
    corte = 100.0 + 1500.0 + 100.0                           # os três trechos da linha do eixo
    assert px.perfil(parte).comprimento == pytest.approx(corte, abs=0.5)
    assert np.linalg.norm(np.diff(px.dobras_da_barra(parte), axis=0), axis=1) == pytest.approx([100.0, 1500.0, 100.0], abs=0.5)
    # área do polígono de 16 lados: n/2 · r² · sen(2π/n)
    area = 16 / 2 * (6.35 / 2) ** 2 * np.sin(2 * np.pi / 16)
    assert px.perfil(parte).peso == pytest.approx(area * corte * 7.85e-6, rel=0.01)
    doc = next(d for d in desenhado[1].documentos if d.nome == "CV.1")
    textos = _textos(doc)
    assert {"100", "1500", "90°", "COMPRIMENTO DE CORTE: 1700 mm, PELO EIXO"} <= set(textos)
    lista = next(d for d in desenhado[1].documentos if d.nome == "Lista de material")
    assert "1700***" in _textos(lista)


def test_cada_ligacao_diferente_tem_detalhe(obra, desenhado):
    _p, e, _g = desenhado
    assert sum(len(t.nos) for t in obra.lidas) == 2          # a terça em cada viga; a viga no pilar já tem o detalhe do nó
    nomes = {d.nome for d in e.documentos}
    assert {f"Detalhe {t.numero:02d}" for t in obra.lidas} <= nomes
    doc = next(d for d in e.documentos if d.nome == f"Detalhe {obra.lidas[0].numero:02d}")
    texto = "\n".join(_textos(doc))
    assert "TERÇA EM VIGA" in texto and '01x PARAFUSO' in texto and 'ø1/2"x1.1/4"' in texto


def test_perspectivas_fachadas_e_cobertura(desenhado):
    _p, e, _g = desenhado
    por = {d.nome: d for d in e.documentos}
    assert {f"Perspectiva {k}" for k in (1, 2, 3, 4)} | {"Locação dos pilares", "Planta da cobertura"} <= set(por)
    assert "FACHADA 1 - ELEVAÇÃO DO EIXO A" in _textos(por["Elevação do eixo A"])
    b = por["Elevação do eixo B"]
    assert "FACHADA 3 - ELEVAÇÃO DO EIXO B" in _textos(b)
    # a do fundo, vista de fora: o eixo 2 à esquerda do 1
    x = {o.anotacao.texto: o.anotacao.pontos[0][0] for o in b.objetos if o.anotacao is not None and o.anotacao.texto in ("1", "2")}
    assert x["2"] < x["1"]
    assert "TÇ.1" in _textos(por["Planta da cobertura"])


def test_a_lista_de_material_fecha_o_projeto(desenhado):
    _p, _e, g = desenhado
    assert not g.nao_couberam
    titulos = [f.titulo for f in g.novas]
    assert titulos[-1].endswith(" - lista de material") and sum("lista de material" in t for t in titulos) == 1
    assert any(t.endswith(" - chapas") for t in titulos)


def test_a_base_diz_o_que_o_arquivo_traz(desenhado):
    _p, e, _g = desenhado
    texto = "\n".join(_textos(next(d for d in e.documentos if d.nome == "Base 01")))
    assert "PLACA ch1: Ch 400 × 300 × 25" in texto and "O BLOCO É SÓ INDICATIVO: A FUNDAÇÃO NÃO ESTÁ NO MODELO" in texto


def test_o_peso_e_o_da_conta(lido):
    f = fb.fabricacao(lido[0])
    vigas = 2 * 38.7 * (tk.VAO - si.H - 2 * tk.FOLGA) / 1000
    pilares = 4 * 38.7 * 3.0
    placas = 4 * 0.4 * 0.3 * 0.025 * 7850
    chapas = 4 * (0.1 * 0.16 - 2 * np.pi * (tk.FURO / 2000) ** 2) * 0.008 * 7850
    terca = fb.pf.perfil("Ue 200 × 75 × 20 × 2,00").massa * 4.2
    barra = 1.7 * 16 / 2 * (6.35 / 2) ** 2 * np.sin(2 * np.pi / 16) * 7.85e-3
    assert f.peso == pytest.approx(vigas + pilares + placas + chapas + terca + barra, rel=1e-3)
    assert all(p.partes[0].tipo == pd.PERFIL for p in lido[0].detalhamentos_metalicos[0].pecas)


def test_a_furacao_diferente_ganha_outro_detalhe(tmp_path):
    """Dois parafusos a 30 mm numa viga e a 50 na outra são duas ligações; a 50 e 50,4 mm, uma; a 30 mm nas duas, ao longo da terça numa e da viga na
    outra, duas."""
    for k, (par, deitado, quantos) in enumerate((((30.0, 50.0), (), 2), ((50.0, 50.4), (), 1), ((30.0, 30.0), (1,), 2))):
        c = tmp_path / f"{k}.ifc"
        tk.gravar(c, par, deitado)
        lidas = [t for t in md.montar(la.edificio(str(c), "Galpão", nivel=0.0)[0]).lidas if len(t.nos[0].parafusos) == 2]
        assert len(lidas) == quantos and sum(len(t.nos) for t in lidas) == 2


def test_furo_do_mesmo_diametro_do_parafuso(tmp_path, monkeypatch):
    monkeypatch.setattr(tk, "FURO", tk.PARAFUSO)
    tk.gravar(tmp_path / "justo.ifc")
    d = la.edificio(str(tmp_path / "justo.ifc"), "Galpão", nivel=0.0)[0].detalhamentos_metalicos[0]
    assert {(b.diametro, b.comprimento) for b in d.parafusos} == {('1/2"', '1 1/4"')}
    chapa = next(x for p in d.pecas if p.marca == "PM.1" for x in p.partes if x.marca == "ch2")
    assert len(chapa.furos) == 2


def test_as_vistas_chamam_todos_os_detalhes(obra, desenhado):
    por = {d.nome: _textos(d) for d in desenhado[1].documentos}
    assert por["Elevação do eixo A"].count("DET. 01") == 2   # a viga nos dois pilares, no detalhe do nó calculado pelo programa
    vistas = {t for nome, ts in por.items() if nome.startswith(("Elevação", "Planta")) for t in ts}
    assert {t.nome for t in obra.lidas} <= vistas


def test_as_duas_pontas_da_barra_rosqueada_sao_dois_nos():
    barra, terca, viga = object(), object(), object()
    a, b = (ll.Ligacao([], [apoio, barra], np.zeros(3)) for apoio in (terca, viga))
    assert a.chave != b.chave
