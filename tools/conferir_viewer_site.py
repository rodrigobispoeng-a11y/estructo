"""G14V.9 (08/12/2026): conferência de ponta a ponta do viewer publicado no site EstructoCalc (D-940).

Pedido do Eng. Rodrigo (08/12/2026, «vamos voltar ao trabalho de publicação do viewer 3D no site»): confirmar que
«Emitir › Gerar viewer» publica no site, devolve o link, e que o link alimenta o QR do bloco do Viewer 3D da folha 001
(perspectivas). Faz o caminho que o engenheiro faria, na janela principal fora da tela:
1. «Gerar viewer» (HTML único) e a publicação no site com a senha do computador (ESTRUCTO_VIEWER_TOKEN);
2. baixa o link devolvido e confere que o site serve o MESMO arquivo (SHA-256) e sem indexação (X-Robots-Tag);
3. confere o link nos critérios das perspectivas («Link do modelo 3D»);
4. gera só a folha «Perspectivas da estrutura», emite em PDF e confere que o bloco do Viewer leva o QR do link;
5. com OpenCV instalado, lê o QR do PDF (pdftoppm ou PyMuPDF) e confere que leva ao link.

Uso (na pasta do repositório, no computador que tem a senha do site):
    python tools/conferir_viewer_site.py <projeto.estr> <pasta de saída> [--armaduras] [--ifc]
Sai com código 0 se tudo confere e grava `conferencia.json` na pasta de saída. A senha nunca é impressa nem gravada.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _log(texto: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {texto}", flush=True)


def baixar(url: str, abrir=urllib.request.urlopen) -> tuple[bytes, dict]:
    pedido = urllib.request.Request(url, headers={"User-Agent": "Estructo"})
    with abrir(pedido, timeout=180) as r:
        return r.read(), {k.lower(): v for k, v in r.headers.items()}


def ler_qr_do_pdf(pdf: Path) -> list[str]:
    """Os textos dos QR da 1ª página do PDF (vazio sem OpenCV). Página a 300 dpi, em faixas para o QR grande."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return []
    imagem = None
    try:
        import fitz                                       # PyMuPDF
        with fitz.open(pdf) as d:
            pix = d[0].get_pixmap(dpi=300, colorspace=fitz.csGRAY)
            imagem = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    except ImportError:
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", "-f", "1", "-l", "1", str(pdf),
                            str(Path(tmp) / "p")], check=True)
            imagem = cv2.imread(str(next(Path(tmp).glob("p*.png"))), cv2.IMREAD_GRAYSCALE)
    detector = cv2.QRCodeDetector()
    ok, textos, _pts, _ = detector.detectAndDecodeMulti(imagem)
    return sorted({t for t in (textos if ok else ()) if t})


def conferir(estr: str, saida: str, armaduras: bool = False, ifc: bool = False) -> dict:
    from estructo import perspectiva as pv
    from estructo.bim.viewer import publicar as pub
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import perspectivas_folha as pf
    from estructo.modelo import arquivo as arq
    from estructo_ui.janelas import gerar_detalhamento as gd
    from tools.emitir_obra import janela_sem_dialogos

    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)
    r: dict = {"projeto": str(estr), "etapas": {}, "tempos": {}}
    if not pub.configurado():
        r["erro"] = f"falta a variável {pub.VARIAVEL_TOKEN} neste computador"
        return r
    projeto = arq.abrir(estr)
    edificio = projeto.edificios[0]
    j = janela_sem_dialogos(projeto, edificio)

    # 1. Gerar viewer (publica sozinho com a senha)
    viewer = destino / f"{edificio.nome}-viewer.html"
    j.pedir_arquivo_viewer = lambda _s: str(viewer)
    j.pedir_opcoes_viewer = lambda: {"armaduras": armaduras, "ifc": ifc}
    t = time.perf_counter()
    _log("gerar viewer e publicar no site")
    j.gerar_viewer(edificio)
    r["tempos"]["gerar_publicar"] = round(time.perf_counter() - t, 1)
    link = json.loads(pub.arquivo_link(viewer).read_text(encoding="utf-8")) if pub.arquivo_link(viewer).is_file() \
        else {}
    url = link.get("url", "")
    r["viewer_mb"] = round(viewer.stat().st_size / 1e6, 2) if viewer.is_file() else None
    r["url"] = url
    r["etapas"]["publicou"] = bool(url)
    if not url:
        r["erro"] = "o site não devolveu o link (ver a barra de estado do programa)"
        return r

    # 2. o site serve o mesmo arquivo
    _log(f"baixando {url}")
    corpo, cab = baixar(url)
    r["sha_local"] = hashlib.sha256(viewer.read_bytes()).hexdigest()
    r["sha_site"] = hashlib.sha256(corpo).hexdigest()
    r["etapas"]["site_serve_o_mesmo_arquivo"] = r["sha_local"] == r["sha_site"]
    r["etapas"]["site_sem_indexacao"] = "noindex" in cab.get("x-robots-tag", "")

    # 3. o link nos critérios das perspectivas
    estilo = pv.EstiloPerspectiva.de_dict(projeto.criterios_pranchas.estilo_perspectiva or None)
    r["etapas"]["link_nos_criterios"] = estilo.link_modelo == url

    # 4. só a folha de perspectivas, emitida em PDF
    def so_perspectivas(self):
        for chave, c in self.caixas.items():
            c.setChecked(chave == gf.PERSPECTIVAS)
        return True
    gd.JanelaGerarDetalhamento.exec = so_perspectivas
    t = time.perf_counter()
    _log("gerar a folha de perspectivas")
    j.gerar_detalhamento()
    folhas = [f for f in edificio.folhas if f.conteudo == "Perspectivas"]
    r["tempos"]["gerar_folha"] = round(time.perf_counter() - t, 1)
    r["etapas"]["folha_perspectivas"] = bool(folhas)
    if not folhas:
        r["erro"] = "a folha de perspectivas não foi gerada"
        return r
    docs = [d for d in edificio.documentos if (getattr(d, "aplicacao", None) or {}).get("tipo") == pf.TIPO_APLICACAO]
    r["etapas"]["bloco_viewer_com_o_link"] = any(d.aplicacao.get("qr") == url for d in docs)
    pasta = destino / "folhas"
    pasta.mkdir(exist_ok=True)
    t = time.perf_counter()
    e = j.emitir_folhas(str(pasta), [f.id for f in folhas], ["pdf"], sem_revisao=True, edificio=edificio)
    r["tempos"]["emitir"] = round(time.perf_counter() - t, 1)
    pdfs = [Path(a) for a in (e.arquivos if e is not None else []) if str(a).lower().endswith(".pdf")]
    r["pdf"] = [str(p) for p in pdfs]

    # 5. o QR impresso leva ao link
    lidos = ler_qr_do_pdf(pdfs[0]) if pdfs else []
    r["qr_lidos"] = lidos
    r["etapas"]["qr_do_pdf_leva_ao_link"] = (url in lidos) if lidos else None    # None = sem OpenCV aqui
    arq.salvar(projeto, str(destino / "conferencia.estr"))
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("estr")
    ap.add_argument("saida")
    ap.add_argument("--armaduras", action="store_true")
    ap.add_argument("--ifc", action="store_true")
    a = ap.parse_args(argv)
    r = conferir(a.estr, a.saida, a.armaduras, a.ifc)
    Path(a.saida, "conferencia.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if not r.get("erro") and all(v is not False for v in r["etapas"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
