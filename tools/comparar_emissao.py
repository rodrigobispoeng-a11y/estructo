"""Emissão real × emissão do Estructo, lado a lado (pedido do Eng. Rodrigo, 07/12/2026: «compare com a emissão real do
projeto lado a lado [...] a ideia é automatizar esse processo para outras obras»).

Casa as folhas pelo TIPO lido do código (padrão do escritório NUMPLA-AGE-FASE-[OBRA-]PLANOS-CODELEM-LOCAL-RXX, nas
variantes usadas nas entregas: FOR-LOC, FORMAS-TERREO, ARM-VIG-TER, PERSPECTIVAS, CORTES-A-B...) e, dentro do tipo,
pela ordem; monta uma imagem por par (real à esquerda, Estructo à direita) e uma tabela de contagem por tipo.

Uso: python tools/comparar_emissao.py <pasta dos PDF da entrega> <pasta dos PDF do Estructo> <saída> [--dpi 55]
Precisa do `pdftoppm` (poppler) no PATH. As imagens têm dados da obra: só no material privado, nunca no repositório.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

TIPOS = (                                   # (tipo, expressão sobre o nome sem acento, espaços como «_»), na ordem
    ("Metálica", r"-MET-"),                 # antes de tudo: «EST-MET-COB-METALICA-PERSPECTIVAS», «LOC-PONTALETES»
    ("Perspectivas", r"PERSPECT|-PER-"),
    ("Fundações", r"ARM-(FUN|BLC|SAP)|ARMADURAS?_D[AO]S_(FUNDA|SAPATA|BLOCO)"),   # e os nomes por extenso (entregas de 2025)
    ("Locação", r"-LOC-|LOCACAO"),             # depois de Fundações: ARM-FUN-LOC é armadura
    ("Pilares", r"ARM-PIL|ARMADURAS?_(DOS_)?PILARES"),
    ("Vigas", r"ARM-VIG|ARMADURAS?_DAS_VIGAS|VIGAS?_PROTENDIDA"),
    ("Lajes protendidas", r"ARM-(LPT|PRT|PRO)|PROTENDID|-PROT-"),
    ("Lajes", r"ARM-LAJ|ARMADURAS?_DAS_LAJES|ARM_(POSITIVA|NEGATIVA)|ARM-(COM|POS|NEG)(-PUN)?-LAJ"),
    ("Escadas", r"ARM-ESC|ESCADA"),
    ("Cortes", r"CORTE|-COR-|-CRT-"),       # «023-SCO-PE-CRT-FOR-GER» (OBRA-1, 10/12) é corte, não fôrma
    ("Fôrmas", r"-FOR-|FORMAS"),
)


def tipo_da_folha(nome: str) -> str:
    """O tipo da folha pelo código do arquivo («?» quando nenhum casa)."""
    n = re.sub(r"\s+", "_", _sem_acento(nome))
    return next((t for t, er in TIPOS if re.search(er, n)), "?")


LOCAIS = (                                  # (local, palavras do código ou do nome que o indicam)
    ("TER", ("TER", "TERREO")), ("SUP", ("SUP", "SUPERIOR")), ("COB", ("COB", "COBERTURA")),
    ("ATC", ("ATC", "ATI", "ATICO")), ("SUB", ("SUB", "SUBSOLO", "1SS", "2SS")), ("TIP", ("TIP", "TIPO")),
    ("RES", ("RES", "RESERVATORIO", "CXA")), ("BAR", ("BAR", "BARRILETE")), ("MEZ", ("MEZ", "MEZANINO")),
)


def _sem_acento(texto: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texto.upper()) if not unicodedata.combining(c))


def local_da_folha(nome: str) -> str:
    """O pavimento da folha pelo código («TER», «SUP»…; «» quando não diz), para casar a folha real com a do
    Estructo do mesmo pavimento: casar só pela ordem punha a vigas do térreo ao lado das do superior."""
    palavras = re.split(r"[-_.\s]+", _sem_acento(Path(nome).stem))
    for local, chaves in LOCAIS:
        if any(c in palavras for c in chaves):
            return local
    return ""


def casar(real: list, est: list) -> list[tuple]:
    """Pares (real, Estructo) do mesmo tipo: primeiro os do mesmo pavimento, na ordem; o resto pela ordem."""
    livres = list(est)
    pares = []
    for r in real:
        loc = local_da_folha(r.name)
        e = next((x for x in livres if loc and local_da_folha(x.name) == loc), None)
        if e is not None:
            livres.remove(e)
        pares.append([r, e])
    for par in pares:
        if par[1] is None and livres and not any(local_da_folha(x.name) and local_da_folha(x.name) ==
                                                 local_da_folha(par[0].name) for x in livres):
            sem = [x for x in livres if not local_da_folha(x.name) or not local_da_folha(par[0].name)]
            if sem:
                par[1] = sem[0]
                livres.remove(sem[0])
    return [tuple(p) for p in pares] + [(None, x) for x in livres]


def agrupar(pasta: Path) -> dict[str, list[Path]]:
    grupos: dict[str, list[Path]] = {}
    for p in sorted(pasta.rglob("*"), key=lambda x: x.name):    # a entrega pode vir em subpastas
        if p.suffix.lower() == ".pdf":
            grupos.setdefault(tipo_da_folha(p.name), []).append(p)
    return grupos


def _png(pdf: Path, dpi: int):
    from PIL import Image
    base = tempfile.mktemp()
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", str(pdf), base], check=True)
    return Image.open(base + ".png").convert("RGB")


def lado_a_lado(real: Path | None, est: Path | None, saida: Path, dpi: int = 55) -> None:
    from PIL import Image, ImageDraw
    a = _png(real, dpi) if real else None
    b = _png(est, dpi) if est else None
    wa = a.width if a else (b.width if b else 100)
    h = max(i.height for i in (a, b) if i is not None)
    img = Image.new("RGB", (wa + (b.width if b else wa) + 30, h + 50), "white")
    d = ImageDraw.Draw(img)
    d.text((10, 15), "EMISSÃO REAL " + (real.name if real else "(sem folha)"), fill="black")
    d.text((wa + 40, 15), "ESTRUCTO " + (est.name if est else "(sem folha)"), fill=(0, 70, 160))
    if a:
        img.paste(a, (0, 50))
    if b:
        img.paste(b, (wa + 30, 50))
    d.line([(wa + 15, 0), (wa + 15, h + 50)], fill="red", width=4)
    img.save(saida, optimize=True)


def comparar(pasta_real: str, pasta_est: str, saida: str, dpi: int = 55) -> str:
    """Grava as imagens e devolve a tabela de contagem (markdown)."""
    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)
    gr, ge = agrupar(Path(pasta_real)), agrupar(Path(pasta_est))
    linhas = ["| Tipo | Real | Estructo |", "|---|---|---|"]
    pares: list[Path] = []
    for tipo in [t for t, _ in TIPOS] + ["?"]:
        r, e = gr.get(tipo, []), ge.get(tipo, [])
        if not r and not e:
            continue
        linhas.append(f"| {tipo} | {len(r)} | {len(e)} |")
        for k, (a, b) in enumerate(casar(r, e)):
            pares.append(destino / f"{tipo.replace(' ', '-')}-{k + 1:02d}.png")
            lado_a_lado(a, b, pares[-1], dpi)
    if pares:                       # um PDF só, na ordem dos tipos, para revisar a obra inteira de uma vez
        from PIL import Image
        imgs = [Image.open(q).convert("RGB") for q in pares]
        imgs[0].save(destino / "LADO-A-LADO.pdf", save_all=True, append_images=imgs[1:], resolution=100)
    tabela = "\n".join(linhas) + "\n"
    (destino / "contagem.md").write_text(tabela, encoding="utf-8")
    return tabela


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta_real")
    ap.add_argument("pasta_estructo")
    ap.add_argument("saida")
    ap.add_argument("--dpi", type=int, default=55)
    a = ap.parse_args(argv)
    print(comparar(a.pasta_real, a.pasta_estructo, a.saida, a.dpi))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
