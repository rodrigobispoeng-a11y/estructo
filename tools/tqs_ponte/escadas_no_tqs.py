"""VI.11k (D-3871): a escada inteira (lances inclinados, patamares e viga do patamar) pela ponte com o TQS V26.

A API do TQS não cria lance inclinado, e a planta com piso auxiliar para na extração das fôrmas (FXEXTME, D-1174). O caminho é o do
aço (`aco_no_tqs`): o edifício é montado sem a escada; o FXEXTME grava o LDF de cada planta; os pisos auxiliares entram pela API,
depois da extração; a escada entra no texto do LDF; o FXFORMAS lê esse texto; e o lote segue sem a etapa das plantas.
Quem calcula os vértices é o `estructo.tqs.ida_escadas`. Só a biblioteca padrão; vai junto do montar_no_tqs.py.
"""
from __future__ import annotations

import re
from pathlib import Path

TOL = 1.0                      # cm: o nó do LDF no ponto do pacote
LARGURA_DA_LINHA = 78


def plantas_com_escada(dados: dict) -> list[tuple[int, dict]]:
    """(índice da planta no edifício, a partir de 1; planta) das que levam a escada no texto."""
    return [(k, p) for k, p in enumerate(dados["plantas"], start=1) if p.get("escadas_ldf")]


def _sem_continuacao(texto: str) -> str:
    return re.sub(r"[ \t]-[ \t]*\n[ \t]*", " ", texto)


def _quebrar(linha: str) -> list[str]:
    """A linha do LDF em pedaços de até 78 colunas, com « -» no fim dos que continuam."""
    saida, atual = [], ""
    for palavra in re.findall(r"\s*(?:'[^']*'|\S+)", linha):
        if atual and len(atual) + len(palavra) + 2 > LARGURA_DA_LINHA:
            saida.append(atual + " -")
            atual, palavra = "", "         " + palavra.strip()
        atual += palavra
    return [*saida, atual]


def _secao(linhas: list[str], inicio: str) -> tuple[int, int]:
    """Índices da linha `inicio` e do FIM dela."""
    try:
        a = next(k for k, x in enumerate(linhas) if x.strip() == inicio)
        return a, next(k for k in range(a + 1, len(linhas)) if linhas[k].strip() == "FIM")
    except StopIteration:
        raise ValueError(f"LDF sem o bloco {inicio}") from None


def _com_blocos_de_laje(texto: str) -> str:
    """Planta sem laje de piso: o TQS grava o LDF sem CAD/LAJES nem GRELHA; entram os blocos vazios que ele grava quando há laje (VI.11l)."""
    traco = "$" + "-" * 78 + "\n"
    if "\nCAD/LAJES\n" not in texto:
        texto = texto.replace("\nCAD/VIGAS\n", "\nCAD/LAJES\n$\nFIM\n" + traco + "CAD/VIGAS\n", 1)
        if "\nGRELHA\n" not in texto:
            texto = texto.rstrip("\n") + "\n" + traco + "GRELHA\nFIM\n"
    return texto


class _Planta:
    """O LDF de uma planta, com os comandos numa linha só, para incluir nós, vigas, lajes e cargas."""

    def __init__(self, texto: str):
        texto = _com_blocos_de_laje(texto.replace("\r\n", "\n"))
        a, b = texto.index("\nGEOMETRIA\n"), texto.index("\nCAD/LAJES\n")
        self.antes, self.linhas, self.depois = texto[:a + 1], _sem_continuacao(texto[a + 1:b]).split("\n"), texto[b:]
        self.nos: dict[int, tuple[float, float]] = {}
        self.niveis: dict[int, dict[int, tuple[float, float]]] = {}
        for x in self._geometria():
            if m := re.match(r"\s*(\d+)\s+(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*$", x):
                self.nos[int(m[1])] = (float(m[2]), float(m[3]))
        if not self.nos:
            raise ValueError("LDF sem nós na GEOMETRIA")
        self.niveis[0] = dict(self.nos)

    def _geometria(self):
        a, b = _secao(self.linhas, "GEOMETRIA")
        return self.linhas[a:b]

    def no(self, xy, nivel: int, criar: bool = True) -> int:
        """O nó do ponto entre os do mesmo nível: o TQS repete o nó coincidente que é de outro piso ou do lance."""
        nos = self.niveis.setdefault(nivel, {})
        d, perto = min(((abs(x - xy[0]) + abs(y - xy[1]), k) for k, (x, y) in nos.items()), default=(TOL + 1, 0))
        if d <= TOL:
            return perto
        if not criar:
            raise ValueError(f"nenhum nó da planta em ({xy[0]:g}; {xy[1]:g}) cm")
        novo = max(self.nos) + 1
        self.nos[novo] = nos[novo] = (float(xy[0]), float(xy[1]))
        a, b = _secao(self.linhas, "GEOMETRIA")
        ultimo = max(k for k in range(a, b) if re.match(r"\s*\d+\s+-?[\d.]+\s*,", self.linhas[k]))
        self.linhas.insert(ultimo + 1, f"{novo:10d} {xy[0]:23.6f},{xy[1]:14.6f}")
        return novo

    def incluir(self, bloco: str, titulo: str, novas: list[str], cabecalho: str) -> None:
        """As linhas depois da última do subtítulo («Geometria de vigas»); sem ele, antes do FIM do bloco."""
        a, b = _secao(self.linhas, bloco)
        k = next((i for i in range(a, b) if self.linhas[i].startswith("$") and self.linhas[i][1:].strip() == titulo), None)
        if k is None:
            self.linhas[b:b] = [cabecalho, *novas]
            return
        fim = k + 1
        while fim < b and self.linhas[fim].strip() == "$":
            fim += 1
        while fim < b and not self.linhas[fim].startswith("$"):
            fim += 1
        self.linhas[fim:fim] = novas

    def no_na_viga(self, viga: str, xy) -> None:
        """Nó «N» no eixo da viga, com o trecho dela dividido em dois iguais e o nó no contorno das lajes vizinhas."""
        a, b = _secao(self.linhas, "GEOMETRIA")
        k = next((i for i in range(a, b) if re.match(rf"\s*{viga}\s+(?:'[^']*'\s+)?EIXO\b", self.linhas[i])), None)
        if k is None:
            raise ValueError(f"viga {viga} fora do LDF")
        cabeca, eixo = self.linhas[k].split("EIXO", 1)
        itens = re.findall(r"\d+(?:[A-Z]+\d*)(?:\s+(?!\d+[A-Z])\S+)*", eixo)
        nos = [int(re.match(r"\d+", x)[0]) for x in itens]
        trecho = next((i for i, (p, q) in enumerate(zip(nos, nos[1:])) if _entre(xy, self.nos[p], self.nos[q])), None)
        if trecho is None:
            raise ValueError(f"o nó ({xy[0]:g}; {xy[1]:g}) cm não está no eixo da {viga}")
        p, q = nos[trecho], nos[trecho + 1]
        novo = self.no(xy, 0)
        k = next(i for i, x in enumerate(self.linhas) if re.match(rf"\s*{viga}\s+(?:'[^']*'\s+)?EIXO\b", x))      # a inclusão do nó desceu a linha
        itens.insert(trecho + 1, f"{novo}N")
        self.linhas[k] = cabeca + "EIXO  " + "".join(f"  {x:<10s}" for x in itens).rstrip()
        self._dividir_trecho(viga, trecho, len(nos) - 1)
        self._no_contorno_das_lajes(p, q, novo)

    def _dividir_trecho(self, viga: str, trecho: int, quantos: int) -> None:
        a, b = _secao(self.linhas, "DIMENSOES")
        k = next((i for i in range(a, b) if re.match(rf"\s*{viga}\s+S1\b", self.linhas[i])), None)
        if k is None:
            raise ValueError(f"viga {viga} sem seção no LDF")
        cabeca, *partes = re.split(r"(?<!\S)S\d+(?!\S)", self.linhas[k])
        ultima, *resto = re.split(r"(?<!\S)(?=VOL\b)", partes[-1], maxsplit=1)
        secoes = [x.strip() for x in (*partes[:-1], ultima)]
        if len(secoes) != quantos:
            raise ValueError(f"viga {viga}: {len(secoes)} seções para {quantos} trechos no LDF")
        secoes.insert(trecho, secoes[trecho])
        self.linhas[k] = f"{cabeca.rstrip()}   " + " ".join([*(f"S{i} {s}" for i, s in enumerate(secoes, start=1)), *resto])

    def _no_contorno_das_lajes(self, p: int, q: int, novo: int) -> None:
        a, b = _secao(self.linhas, "GEOMETRIA")
        for k in range(a, b):
            m = re.match(r"(\s*L\d+\s.*?\bAREA\s+[\d.]+)(.*?)(\sANG\s.*)$", self.linhas[k])
            if not m or " INC " in m[2]:
                continue
            vertices = re.findall(r"\s+\d+(?:\s+[A-Z]\S*(?:\s+[\d.]+)?)*", m[2])
            nos = [int(v.split()[0]) for v in vertices]
            for i, n in enumerate(nos):
                if {n, nos[(i + 1) % len(nos)]} == {p, q}:
                    vertices.insert(i + 1, f"{novo:6d}")
                    self.linhas[k] = m[1] + "".join(vertices) + m[3]
                    break

    def texto(self) -> str:
        partes = [y for x in self.linhas for y in ([x] if x.startswith("$") or len(x) <= LARGURA_DA_LINHA else _quebrar(x))]
        return self.antes + "\n".join(partes) + self.depois


def _entre(q, a, b) -> bool:
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = (ux * ux + uy * uy) ** 0.5
    if not L:
        return False
    t, d = ((q[0] - a[0]) * ux + (q[1] - a[1]) * uy) / L, abs((q[0] - a[0]) * uy - (q[1] - a[1]) * ux) / L
    return d <= TOL and TOL < t < L - TOL


def _vertices(pl: _Planta, vertices: list[dict]) -> str:
    saida = ""
    for v in vertices:
        saida += f"{pl.no(v['xy'], v['nivel'], criar=v['nivel'] != 0):6d}"
        saida += f" {v['marca']}" if v["marca"] else ""
        saida += f" DFS {v['dfs']:.2f}" if "dfs" in v else ""
    return saida


def completar_ldf(texto: str, planta: dict, indice: int) -> str:
    """O LDF da planta com a escada do pacote. ValueError se o texto não tiver o que ela precisa."""
    pl, dados = _Planta(texto), planta["escadas_ldf"]
    for x in dados["nos_em_viga"]:
        pl.no_na_viga(x["viga"], x["xy"])
    vigas, dim_vigas, lajes, dim_lajes = [], [], [], []
    for v in dados["vigas"]:
        nos = "".join(f"  {str(pl.no(q['xy'], v['nivel'])) + q['pilar']:<10s}" for q in v["nos"])
        vigas.append(f"  {v['nome']:<7s} EIXO{nos}".rstrip())
        dim_vigas.append(f"  {v['nome']:<6s} S1 {v['b']:.1f}/{v['h']:.1f} PAX {v['nivel']}")
    for d in dados["lances"]:
        lajes.append(f"  {d['nome']:<6s} '{d['titulo']}' GRE LANCE {d['piso']:.2f} {d['espelho']:.2f} {d['espelhos']} AREA {d['area']:.2f} "
                     f"INC {d['comprimento']:.2f} {d['largura']:.2f} {d['alto']:.2f} {d['baixo']:.2f} {indice} {d['ordem']} {d['angulo']:.2f}"
                     f"{_vertices(pl, d['vertices'])} ANG 0.000 IDENTESC 'Escada-{d['conjunto']}'")
        dim_lajes.append(f"  {d['nome']:<6s} {d['espessura']:.3f} PAX -1 LARM 2 2")
    for p in dados["patamares"]:
        lajes.append(f"  {p['nome']:<6s} GRE PATAMAR AREA {p['area']:.2f}{_vertices(pl, p['vertices'])} ANG 0.000 IDENTESC 'Escada-{p['conjunto']}'")
        dim_lajes.append(f"  {p['nome']:<6s} {p['espessura']:.3f} PAX {p['nivel']} LARM 2 1")
    pl.incluir("GEOMETRIA", "Geometria de vigas", vigas, "$\n$     Geometria de vigas\n$")
    pl.incluir("GEOMETRIA", "Geometria de lajes", lajes, "$\n$     Geometria de lajes\n$")
    pl.incluir("DIMENSOES", "Dimensões de vigas", dim_vigas, "$\n$     Dimensões de vigas\n$")
    pl.incluir("DIMENSOES", "Dimensões de lajes", dim_lajes, "$\n$     Dimensões de lajes\n$")
    for caso, nomes in ((1, ("G", "Q")), (3, ("G",)), (4, ("Q",))):         # total, permanentes e acidentais, como o Modelador escreve
        das_vigas = [f"   {v['nome']:<7s} DIS {x:7.4f}" for v in dados["vigas"] if (x := _soma(v, nomes))]
        das_lajes = [f"   {lj['nome']:<7s} ADI {x:7.4f}" for lj in (*dados["lances"], *dados["patamares"]) if (x := _soma(lj, nomes))]
        if "G" in nomes:                                   # à parte, como o usuário do TQS lança: ele não pesa os degraus (D-3872)
            das_lajes += [f"   {d['nome']:<7s} ADI {d['degraus']:7.4f}" for d in dados["lances"] if d.get("degraus")]
        if das_vigas:
            pl.incluir(f"CARGAS CASO {caso}", "Cargas em vigas", das_vigas, "$\n$\tCargas em vigas\n$")
        if das_lajes:
            pl.incluir(f"CARGAS CASO {caso}", "Cargas em lajes", das_lajes, "$\n$\tCargas em lajes\n$")
    return pl.texto()


def _soma(elemento: dict, casos: tuple[str, ...]) -> float:
    return sum(elemento["cargas"].get(c, 0.0) for c in casos)


PAVIMENTOS_DO_MODELADOR = "MODELPAVX.DAT"


def pisos_no_modelpavx(texto: str, pisos: dict[str, list[float]]) -> str:
    """O MODELPAVX.DAT com os pisos auxiliares: «inclinado» e a lista de rebaixos (m), com o 0 do piso da planta na frente. A API grava os
    pisos no edifício e não refaz este arquivo; no edifício feito no Modelador os dois concordam."""
    for planta, rebaixos in pisos.items():
        itens = "".join(f"      <CEdifPax>\n       <m_dfspiso>{_exponencial(d)}</m_dfspiso>\n       <m_idrevit>0</m_idrevit>\n      </CEdifPax>\n"
                        for d in (0.0, *rebaixos))
        novo = (f"<m_edifpaxlis>\n     <m_inclinado>1</m_inclinado>\n     <m_numdfspiso>{len(rebaixos) + 1}</m_numdfspiso>\n     <m_dfspiso>\n{itens}"
                "     </m_dfspiso>\n    </m_edifpaxlis>")
        padrao = rf"(<m_nompav>{re.escape(planta)}</m_nompav>(?:(?!</CModelPavDad>).)*?)<m_edifpaxlis>.*?</m_edifpaxlis>"
        texto, n = re.subn(padrao, lambda m, novo=novo: m[1] + novo, texto, count=1, flags=re.S)
        if not n:
            raise ValueError(f"{PAVIMENTOS_DO_MODELADOR} sem a planta {planta}")
    return texto


def _exponencial(v: float) -> str:
    mantissa, expoente = f"{v:.14e}".split("e")
    return f"{mantissa}e{int(expoente):+04d}"


def gravar_pisos(TQSBuild, nome: str, dados: dict, pasta_tqs=None, log=print) -> None:
    """Os pisos auxiliares no edifício já montado, depois do FXEXTME: ele para numa planta que já os tenha (D-1174)."""
    ed = TQSBuild.Building()
    ed.file.SuppressMessages(1)
    if ed.file.Open(nome) != 0:
        raise RuntimeError(f"o TQS não abriu {nome}")
    fp = ed.floorsplan
    pedidos = {}
    for indice, planta in plantas_com_escada(dados):
        niveis = {n["numero"]: n["desnivel"] / 100.0 for n in planta["niveis_auxiliares"]}
        i, quantos = indice - 1, max(niveis)
        fp.SetSlopedElements(i, 1)                  # sem a marca o TQS não guarda os pisos
        fp.SetAuxiliaryFloorsNumber(i, quantos)
        for k in range(1, quantos + 1):
            fp.SetAuxiliaryFloorUnderneath(i, k - 1, niveis.get(k, 0.0))
        pedidos[i] = [niveis.get(k, 0.0) for k in range(1, quantos + 1)]
    if ed.file.Save() != 0:
        raise RuntimeError(f"o TQS não gravou os pisos auxiliares de {nome}")
    relido = TQSBuild.Building()
    relido.file.SuppressMessages(1)
    relido.file.Open(nome)
    for i, esperados in pedidos.items():
        lidos = [relido.floorsplan.GetAuxiliaryFloorUnderneath(i, k) for k in range(relido.floorsplan.GetAuxiliaryFloorsNumber(i))]
        log(f"{dados['plantas'][i]['nome']}: pisos auxiliares gravados {lidos} m")
        if len(lidos) < len(esperados) or any(abs(a - b) > 1e-4 for a, b in zip(esperados, lidos)):
            raise RuntimeError(f"pisos auxiliares {lidos} m no edifício, esperados {esperados}")
    if pasta_tqs:
        arquivo = Path(pasta_tqs) / PAVIMENTOS_DO_MODELADOR
        texto = arquivo.read_bytes().decode("cp1252").replace("\r\n", "\n")
        novo = pisos_no_modelpavx(texto, {dados["plantas"][i]["nome"]: v for i, v in pedidos.items()})
        arquivo.write_bytes(novo.replace("\n", "\r\n").encode("cp1252"))
