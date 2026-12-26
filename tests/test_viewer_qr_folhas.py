"""G14V.10 (08/12/2026): o link do viewer publicado chega à folha 001 já gerada e para dentro do próprio viewer.

Pedido do Eng. Rodrigo (08/12/2026, publicação do viewer no site): o cliente lê o QR do bloco do Viewer 3D da folha 001
e abre o modelo no navegador. A conferência de ponta a ponta (G14V.9) mostrou que a folha gerada antes da publicação
guardava o lugar vazio do QR, e que o viewer embutia a folha sem o QR.
Oráculo: a matriz do QR (`modulos_do_qr`, ISO/IEC 18004 pela biblioteca segno) contada à mão, uma hachura por trecho
contínuo de módulos escuros de cada linha (sem a zona de silêncio, que é toda clara).
"""
from __future__ import annotations

import pytest

from estructo.desenho import documento as dd
from estructo.desenho import emitir as emt
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import perspectivas_folha as pf
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from tests.test_cena3d import _edificio

LINK = "https://estructocalc.com.br/v/UtCQiO3n-jcqB2OrqSXayOmF"


def _trechos_escuros(link: str) -> int:
    n = 0
    for linha in pf.modulos_do_qr(link):
        anterior = False
        for escuro in linha:
            if escuro and not anterior:
                n += 1
            anterior = escuro
    return n


@pytest.fixture
def obra_sem_link():
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    r = gf.gerar(ed, {gf.PERSPECTIVAS})
    for f in r.novas:
        ed.folhas.append(f)
    cm.aplicar(ed, r.diferenca)
    return projeto, ed, r.novas[0]


def _bloco(ed):
    return next(d for d in ed.documentos if d.aplicacao.get("coluna_das_notas"))


def test_link_novo_refaz_o_bloco_do_viewer_sem_mexer_no_lugar(obra_sem_link):
    _projeto, ed, _folha = obra_sem_link
    bloco = _bloco(ed)
    assert bloco.aplicacao["qr"] == ""
    caixa_antes = dd.caixa(bloco)
    dif = pf.ligar_qr_dos_documentos(ed, LINK)
    assert dif is not None and [e.id for e in dif.alterados] == [bloco.id]
    cm.aplicar(ed, dif)
    bloco = _bloco(ed)
    assert bloco.aplicacao["qr"] == LINK and dd.validar(bloco) == []
    hachuras = [o for o in bloco.objetos if o.nivel == pf.NIVEL_QR and o.anotacao is not None]
    assert len(hachuras) == _trechos_escuros(LINK)        # sem a imagem particular do celular: só o QR da direita
    assert dd.caixa(bloco) == pytest.approx(caixa_antes)   # o bloco não sai do lugar na folha
    assert "QR CODE" not in [o.anotacao.texto for o in bloco.objetos if o.anotacao is not None
                             and o.anotacao.tipo == "Texto"]
    assert pf.ligar_qr_dos_documentos(ed, LINK) is None    # já em dia: nada muda
    cm.reverter(ed, dif)                                  # uma ação só no desfazer
    assert _bloco(ed).aplicacao["qr"] == ""


def test_regravar_so_os_arquivos_que_ja_estao_na_pasta(obra_sem_link, tmp_path):
    projeto, ed, folha = obra_sem_link
    r = emt.emitir(projeto, ed, [folha.id], tmp_path, "08/12/2026", ["pdf"], sem_revisao=True)
    assert len(r.arquivos) == 1
    pdf = tmp_path / r.arquivos[0].split("/")[-1].split("\\")[-1]
    antes = pdf.read_bytes()
    cm.aplicar(ed, pf.ligar_qr_dos_documentos(ed, LINK))
    feitos = emt.regravar_na_pasta(projeto, ed, {folha.id}, tmp_path)
    assert feitos == [str(pdf)]                           # o DXF não estava na pasta: não é criado
    assert not list(tmp_path.glob("*.dxf")) and pdf.read_bytes() != antes
    assert emt.regravar_na_pasta(projeto, ed, {folha.id}, tmp_path / "outra") == []


def test_gerar_viewer_leva_a_folha_com_o_qr_para_dentro_do_viewer(qtbot, tmp_path, monkeypatch, obra_sem_link):
    from estructo.bim.viewer import publicar as pub
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto, ed, folha = obra_sem_link
    emt.emitir(projeto, ed, [folha.id], tmp_path, "08/12/2026", ["pdf"], sem_revisao=True)
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto)
    monkeypatch.setenv(pub.VARIAVEL_TOKEN, "senha")
    publicados = []

    def publicar(caminho):
        publicados.append(open(caminho, "rb").read())
        return LINK
    monkeypatch.setattr(pub, "publicar_viewer", publicar)
    caminho = str(tmp_path / "obra.html")
    jp.pedir_arquivo_viewer = lambda _s: caminho
    jp.pedir_opcoes_viewer = lambda: {"armaduras": False, "ifc": False}
    jp.gerar_viewer(ed)
    assert _bloco(ed).aplicacao["qr"] == LINK
    assert len(publicados) == 2 and publicados[0] != publicados[1]   # 2ª passada: a folha 001 já com o QR
    publicados.clear()
    jp.gerar_viewer(ed)                                   # link e QR já em dia: uma passada só
    assert len(publicados) == 1
