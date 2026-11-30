"""G14V.1: visualizador leve para cliente e obra (pacote HTML único, sem o Estructo).

`exportar_viewer` grava um arquivo `.html` que abre em qualquer navegador (celular da obra, computador do cliente),
sem instalar nada e sem internet: o modelo 3D vai embutido como malha (posições e índices em base64) e as pranchas
(PDF ou PNG) vão embutidas como data URI. O desenho é WebGL puro, escrito aqui (sem three.js nem CDN), no estilo
Trimble aprovado no #676: cinza 0.75/0.75/0.73 por tipo (`estilo3d.CORES_TIPO`), câmera axonométrica az −50°,
elevação 23°, campo 49°, seleção com contorno amarelo #FDCB14. O QR das pranchas (G.10b4, `link_modelo`, PR #726)
aponta para o endereço onde este arquivo for publicado.

Sem Qt: só domínio (`Cena3D` com o renderer nulo, que já recorta os encontros pilar > viga > laje, VIS-09).
"""
from __future__ import annotations

import base64
import html
import json
import mimetypes
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from estructo.estilo3d import EstiloVisualizacao
from estructo.geometria.solidos import Prisma, SolidoMalha
from estructo.geometria.triangulacao import triangular

VERSAO_PACOTE = 1
MODELO_HTML = Path(__file__).with_name("viewer.html")


@dataclass
class Malha:
    """Malha triangular de um sólido: vértices (x, y, z em m) e triângulos anti-horários vistos de fora."""
    vertices: list[tuple[float, float, float]] = field(default_factory=list)
    triangulos: list[tuple[int, int, int]] = field(default_factory=list)

    def volume(self) -> float:
        """Volume pelo teorema da divergência (soma dos tetraedros com a origem, ⅙ Σ a·(b×c))."""
        v = 0.0
        for i, j, k in self.triangulos:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = self.vertices[i], self.vertices[j], self.vertices[k]
            v += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        return v / 6.0

    def arestas_vivas(self, angulo_graus: float = 20.0) -> list[tuple[int, int]]:
        """G14V.4: arestas desenhadas no viewer (como o Trimble): borda livre ou dobra entre faces com ângulo maior que
        `angulo_graus`. As diagonais da triangulação (faces coplanares) ficam de fora."""
        import math
        normais = []
        for i, j, k in self.triangulos:
            a, b, c = self.vertices[i], self.vertices[j], self.vertices[k]
            u = [b[n] - a[n] for n in range(3)]
            w = [c[n] - a[n] for n in range(3)]
            nx, ny, nz = u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]
            tam = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            normais.append((nx / tam, ny / tam, nz / tam))
        por_aresta: dict[tuple[int, int], list[int]] = {}
        for t, tri in enumerate(self.triangulos):
            for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                por_aresta.setdefault((min(a, b), max(a, b)), []).append(t)
        limite = math.cos(math.radians(angulo_graus))
        vivas = []
        for aresta, faces in por_aresta.items():
            if len(faces) != 2 or sum(x * y for x, y in zip(normais[faces[0]], normais[faces[1]])) < limite:
                vivas.append(aresta)
        return sorted(vivas)


def _aberto(anel):
    anel = list(anel)
    if len(anel) > 1 and anel[0] == anel[-1]:
        anel.pop()
    return anel


def _area(anel) -> float:
    return 0.5 * sum(anel[i][0] * anel[(i + 1) % len(anel)][1] - anel[(i + 1) % len(anel)][0] * anel[i][1]
                     for i in range(len(anel)))


def malha_do_solido(p: Prisma) -> Malha:
    """Malha fechada do prisma reto (base triangulada em z0 e z1 e uma faixa de 2 triângulos por lado de cada anel)
    ou a malha pronta do `SolidoMalha`."""
    if isinstance(p, SolidoMalha) and p.vertices:
        return Malha([tuple(map(float, v)) for v in p.vertices], [tuple(t) for t in p.triangulos])
    pts, tris = triangular(p.contorno, p.furos)
    n = len(pts)
    m = Malha()
    m.vertices = [(x, y, p.z0) for x, y in pts] + [(x, y, p.z1) for x, y in pts]
    m.triangulos = [(a, c, b) for a, b, c in tris]                 # fundo: normal para baixo
    m.triangulos += [(a + n, b + n, c + n) for a, b, c in tris]    # topo: normal para cima
    # anéis na ordem dos pontos devolvidos: contorno anti-horário, furos horários (lado de fora = vazio do furo)
    base = 0
    for k, anel in enumerate([_aberto(p.contorno)] + [_aberto(f) for f in p.furos]):
        q = len(anel)
        idx = list(range(base, base + q))
        sentido = _area(anel) > 0
        if (k == 0) != sentido:
            idx.reverse()
        for s in range(q):
            i, j = idx[s], idx[(s + 1) % q]
            m.triangulos += [(i, j, j + n), (i, j + n, i + n)]
        base += q
    return m


def _nome_da_peca(elemento_id: str, nomes: dict[str, str]) -> str:
    """Nome que o cliente reconhece (P1, V3, L2); peça interna «<id>#cubeta:17» vira «L3 · cubeta 17»."""
    base, _, resto = elemento_id.partition("#")
    nome = nomes.get(base, nomes.get(elemento_id, base))
    return f"{nome} · {resto.replace(':', ' ')}" if resto else nome


def _b64(fmt: str, valores: Sequence) -> str:
    return base64.b64encode(struct.pack(f"<{len(valores)}{fmt}", *valores)).decode("ascii")


@dataclass
class Prancha:
    titulo: str
    caminho: Path


EXTENSOES_PRANCHA = (".pdf", ".png", ".jpg", ".jpeg")


def pranchas_da_pasta(pasta: str | Path) -> list[Prancha]:
    """G14V.2: as folhas emitidas (PDF; PNG/JPG se houver) da pasta onde o viewer é gravado, em ordem de nome
    (EST-01, EST-02…); o mesmo nome em PDF e em imagem entra uma vez só, pelo PDF."""
    pasta = Path(pasta)
    if not pasta.is_dir():
        return []
    por_nome: dict[str, Path] = {}
    for c in sorted(pasta.iterdir()):
        if c.is_file() and c.suffix.lower() in EXTENSOES_PRANCHA:
            atual = por_nome.get(c.stem)
            if atual is None or c.suffix.lower() == ".pdf":
                por_nome[c.stem] = c
    return [Prancha(nome, por_nome[nome]) for nome in sorted(por_nome)]


def dados_do_modelo(edificio, estilo: EstiloVisualizacao | None = None) -> dict:
    """Peças do edifício para o viewer: uma entrada por sólido exibido, com tipo, pavimento, cor e malha."""
    from estructo.cena3d import Cena3D
    estilo = estilo or EstiloVisualizacao()
    cena = Cena3D()
    cena.carregar(edificio)
    from estructo.bim.dxf_3d import nomes_dos_elementos
    nomes = nomes_dos_elementos(edificio)
    nomes_pav = {pv.id: (pv.nome or pv.id) for pv in getattr(edificio, "pavimentos", [])}
    pecas = []
    for p in cena.exibidos.values():
        try:
            m = malha_do_solido(p)
        except ValueError:
            continue
        if not m.triangulos:
            continue
        cor = getattr(p, "cor", None) if isinstance(p, SolidoMalha) else None
        pecas.append({
            "id": p.id, "elemento": _nome_da_peca(p.elemento_id, nomes), "tipo": p.tipo,
            "pavimento": nomes_pav.get(p.pavimento_id, p.pavimento_id),
            "cor": [round(c, 4) for c in (cor or estilo.cor(p.tipo))],
            "volume": round(abs(m.volume()), 4),
            "v": _b64("f", [c for v in m.vertices for c in v]),
            "i": _b64("I", [i for t in m.triangulos for i in t]),
            "a": _b64("I", [i for a in m.arestas_vivas() for i in a]),
        })
    return {"versao": VERSAO_PACOTE, "edificio": getattr(edificio, "nome", "") or "Edifício",
            "pavimentos": list(dict.fromkeys(nomes_pav.values())), "pecas": pecas}


def _data_uri(caminho: Path) -> str:
    tipo = mimetypes.guess_type(str(caminho))[0] or "application/octet-stream"
    return f"data:{tipo};base64," + base64.b64encode(Path(caminho).read_bytes()).decode("ascii")


def html_do_viewer(edificio, pranchas: Iterable[Prancha] = (), titulo: str = "", obra: str = "",
                   estilo: EstiloVisualizacao | None = None) -> str:
    dados = dados_do_modelo(edificio, estilo)
    dados["titulo"] = titulo or dados["edificio"]
    dados["obra"] = obra
    dados["pranchas"] = [{"titulo": pr.titulo, "uri": _data_uri(pr.caminho),
                          "pdf": Path(pr.caminho).suffix.lower() == ".pdf"} for pr in pranchas]
    corpo = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    modelo = MODELO_HTML.read_text(encoding="utf-8")
    return (modelo.replace("__TITULO__", html.escape(dados["titulo"]))
            .replace("/*__DADOS__*/null", corpo))


def exportar_viewer(edificio, destino: str | Path, pranchas: Iterable[Prancha] = (), titulo: str = "",
                    obra: str = "") -> Path:
    destino = Path(destino)
    destino.write_text(html_do_viewer(edificio, pranchas, titulo, obra), encoding="utf-8")
    return destino


def main(argv: Sequence[str] | None = None) -> None:
    """python -m estructo.bim.viewer projeto.estr saida.html [prancha.pdf ...]"""
    import sys
    from estructo.modelo.arquivo import abrir
    args = list(sys.argv[1:] if argv is None else argv)
    projeto = abrir(args[0])
    obra = getattr(getattr(projeto, "obra", None), "nome", "") or ""
    pranchas = [Prancha(Path(a).stem, Path(a)) for a in args[2:]]
    saida = exportar_viewer(projeto.edificios[0], args[1], pranchas, obra=obra)
    print(saida)
