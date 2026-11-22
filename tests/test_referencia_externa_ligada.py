"""P.17g (Eng. Rodrigo, 21/11/2026, D-392 item 10): a referência externa fica ligada ao arquivo DXF e recarrega quando
ele muda; configuração por referência (cores originais, bloquear seleção, escala, visível). Só domínio, sem Qt.

Oráculos à mão, no DXF montado aqui em cm ($INSUNITS = 5, fator 0,01 para m):
- camada ARQ com ACI 1; ACI 1 = vermelho (255, 0, 0), ACI 3 = verde (0, 255, 0), ACI 5 = azul (0, 0, 255) pela
  tabela padrão de cores do AutoCAD (índices 1 a 7 são as cores puras);
- linha (0; 0)–(450; 0) cm na camada ARQ com cor BYLAYER → (0; 0)–(4,5; 0) m, #FF0000;
- círculo (100; 100) r = 50 cm com ACI 3 → centro (1; 1) m, r = 0,5 m, #00FF00;
- bloco PORTA com a linha (0; 0)–(100; 0) cm em cor BYBLOCK, inserido em (200; 300) cm com ACI 5 → linha
  (2; 3)–(3; 3) m, #0000FF.
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import referencia_externa as rx
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from tools.exemplo_3d import edificio_exemplo


def _dxf(caminho, linha_extra: bool = False) -> None:
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 5
    doc.layers.add("ARQ", color=1)
    bloco = doc.blocks.new("PORTA")
    bloco.add_line((0, 0), (100, 0), dxfattribs={"color": 0})
    msp = doc.modelspace()
    msp.add_line((0, 0), (450, 0), dxfattribs={"layer": "ARQ"})
    msp.add_circle((100, 100), 50, dxfattribs={"color": 3})
    msp.add_blockref("PORTA", (200, 300), dxfattribs={"color": 5})
    if linha_extra:                                   # a arquitetura mudou: parede nova (0; 500)–(450; 500) cm
        msp.add_line((0, 500), (450, 500), dxfattribs={"layer": "ARQ"})
    doc.saveas(caminho)


def _inserida(tmp_path):
    ed = edificio_exemplo()
    pav = ed.pavimentos[-1]
    arquivo = tmp_path / "arquitetura.dxf"
    _dxf(arquivo)
    dif = rx.inserir_referencia(ed, pav.id, arquivo)
    cm.aplicar(ed, dif)
    return ed, pav, arquivo, pav.desenhos[-1]


def _resumo(prims):
    return sorted((p.tipo, [tuple(round(c, 9) for c in q) for q in p.pontos], round(p.raio, 9)) for p in prims)


def test_referencia_guarda_arquivo_assinatura_cores_e_padroes(tmp_path):
    ed, pav, arquivo, ref = _inserida(tmp_path)
    cfg = rx.config(ref)
    assert cfg["arquivo"] == str(arquivo.resolve()) and cfg["assinatura"] == rx.assinatura_do_arquivo(arquivo)
    assert len(cfg["assinatura"]) == 40                               # SHA-1 em hexadecimal
    pares = sorted(zip([p["tipo"] for p in ref.conteudo["primitivas"]], cfg["cores"]))
    assert pares == [("Círculo", "#00FF00"), ("Linha", "#0000FF"), ("Linha", "#FF0000")]
    assert (cfg["cores_originais"], cfg["bloqueada"], cfg["escala"], cfg["visivel"]) == (False, False, 1.0, True)
    assert rx.estado(ref) == "Em dia" and rx.referencias_do_pavimento(pav) == [ref]
    assert el.validar_desenho(ref, "d") == []


def test_configurar_escala_visibilidade_bloqueio_e_cores(tmp_path):
    """Escala 2 em torno da inserção (0; 0): a linha (0; 0)–(4,5; 0) vira (0; 0)–(9; 0); o círculo (1; 1) r 0,5 vira
    (2; 2) r 1; a porta (2; 3)–(3; 3) vira (4; 6)–(6; 6). O Ctrl+Z volta tudo."""
    ed, pav, _arquivo, ref = _inserida(tmp_path)
    dif = rx.configurar_referencia(ed, ref.id, escala=2.0, visivel=False, bloqueada=True, cores_originais=True)
    cm.aplicar(ed, dif)
    ref = pav.desenhos[-1]
    cfg = rx.config(ref)
    assert (cfg["cores_originais"], cfg["bloqueada"], cfg["escala"], cfg["visivel"]) == (True, True, 2.0, False)
    prims, _ = dt.expandir(ref, 50)
    assert _resumo(prims) == [("Círculo", [(2.0, 2.0)], 1.0), ("Linha", [(0.0, 0.0), (9.0, 0.0)], 0.0),
                              ("Linha", [(4.0, 6.0), (6.0, 6.0)], 0.0)]
    cm.reverter(ed, dif)
    assert rx.config(pav.desenhos[-1])["escala"] == 1.0
    with pytest.raises(cm.ComandoRecusado, match="escala"):
        rx.configurar_referencia(ed, ref.id, escala=0.0)
    with pytest.raises(cm.ComandoRecusado, match="não se configuram"):
        rx.configurar_referencia(ed, ref.id, arquivo="outro.dxf")


def test_dxf_alterado_recarrega_mantendo_a_configuracao(tmp_path):
    ed, pav, arquivo, ref = _inserida(tmp_path)
    cm.aplicar(ed, rx.configurar_referencia(ed, ref.id, escala=2.0, bloqueada=True))
    _dxf(arquivo, linha_extra=True)
    ref = pav.desenhos[-1]
    assert rx.estado(ref) == "Arquivo alterado" and rx.referencias_alteradas(ed) == [ref.id]
    dif = rx.recarregar_referencia(ed, ref.id)
    cm.aplicar(ed, dif)
    ref = pav.desenhos[-1]
    assert rx.estado(ref) == "Em dia" and rx.referencias_alteradas(ed) == []
    assert len(ref.conteudo["primitivas"]) == 4 and len(rx.config(ref)["cores"]) == 4
    assert (rx.config(ref)["escala"], rx.config(ref)["bloqueada"]) == (2.0, True)    # a configuração fica
    prims, _ = dt.expandir(ref, 50)
    assert ("Linha", [(0.0, 10.0), (9.0, 10.0)], 0.0) in _resumo(prims)             # (0; 5)–(4,5; 5) m × 2
    cm.reverter(ed, dif)
    assert len(pav.desenhos[-1].conteudo["primitivas"]) == 3


def test_arquivo_sumido_mantem_a_ultima_copia_e_acha_na_pasta_do_projeto(tmp_path):
    ed, pav, arquivo, ref = _inserida(tmp_path)
    outra = tmp_path / "projeto_copiado"
    outra.mkdir()
    arquivo.rename(outra / "arquitetura.dxf")
    assert rx.estado(ref) == "Arquivo não encontrado"
    with pytest.raises(cm.ComandoRecusado, match="não encontrado"):
        rx.recarregar_referencia(ed, ref.id)
    assert len(pav.desenhos[-1].conteudo["primitivas"]) == 3                       # a última cópia continua
    assert rx.localizar_arquivo(ref, outra) == outra / "arquitetura.dxf"
    assert rx.estado(ref, outra) == "Em dia"


def test_referencia_antiga_sem_arquivo_continua_valida(tmp_path):
    """Referência gravada antes do P.17g (sem o campo «referencia»): lê, desenha em escala 1 e diz «Sem arquivo»."""
    ed, pav, _arquivo, ref = _inserida(tmp_path)
    conteudo = dict(ref.conteudo)
    conteudo.pop("referencia")
    cm.aplicar(ed, cm.alterar(ed, ref.id, conteudo=conteudo))
    ref = pav.desenhos[-1]
    assert rx.estado(ref) == "Sem arquivo ligado" and rx.config(ref)["escala"] == 1.0
    prims, _ = dt.expandir(ref, 50)
    assert ("Linha", [(0.0, 0.0), (4.5, 0.0)], 0.0) in _resumo(prims)
