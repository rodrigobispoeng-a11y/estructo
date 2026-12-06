"""T.10: números do aceite do gate G11T (PLANEJAMENTO 13.8) num edifício importado do TQS. Sem Qt.

O aceite pede, em cada edifício escolhido pelo Eng. Rodrigo (T.0):
1. fôrmas: todo elemento reconhecido ou listado como pendência, a planta do Estructo contra a `FOR<nnnn>` do TQS
   (`formas_dxf.conferir_edificio`) sem diferença acima da tolerância;
2. armaduras: as posições lidas iguais às da tabela do TQS (`<prancha>_TB.LST`, `tabela_ferros.comparar`: aço, ø e
   quantidade exatos, C ± 1 cm), o peso por bitola do resumo dentro da tolerância de resolução da listagem (D-797) e
   a fração de elementos que caiu na reserva (T.8), por tipo;
3. emissão em DXF e PDF (a ferramenta `tools/aceite_g11t.py` emite e mede);
4. tempo e número de ações da importação à emissão num pavimento (a ferramenta mede).

Este módulo só conta, a partir do edifício importado (`edificio_pasta.importar`) com os detalhes gravados
(`Edificio.documentos`, depois do Detalhar) e do resultado da conferência da fôrma. Não decide o aceite: o relatório
mostra os números ao lado das tolerâncias, e quem aceita é o Eng. Rodrigo.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.desenho import relacao_ferros as rf
from estructo.tqs import tabela_ferros as tf
from estructo.tqs.trava import armadura_do_detalhe

TIPOS = ("pilar", "viga", "bloco", "sapata", "laje")
ROTULOS = {"pilar": "Pilares", "viga": "Vigas", "bloco": "Blocos", "sapata": "Sapatas", "laje": "Lajes (por planta)"}


# --- 2. Cobertura: de onde veio a armadura de cada elemento ----------------------------------------------------------
@dataclass
class Cobertura:
    """Elementos de um tipo: com a armadura do DWG nativo do TQS, promovidos a ferros pelo DXF (sapata conferida,
    T.5/T.8), como desenho do DXF (reserva, T.8) e sem armadura do TQS (sem DWG nem DXF)."""
    tipo: str
    total: int = 0
    dwg: int = 0
    dxf_ferros: int = 0
    reserva: int = 0
    sem: list[str] = field(default_factory=list)
    # com armadura do TQS (DWG ou DXF em ferros) e sem detalhe depois do Detalhar: a armadura lida não se desenha
    sem_detalhe: list[str] = field(default_factory=list)

    @property
    def fracao_reserva(self) -> float:
        """Fração dos elementos com armadura do TQS que caiu na reserva como desenho (critério 2 do G11T)."""
        com = self.dwg + self.dxf_ferros + self.reserva
        return self.reserva / com if com else 0.0


def _origem(elem) -> str:
    dados = getattr(elem, "armadura_tqs", None) or {}
    if dados:
        return "dxf_ferros" if dados.get("leitor") == "dxf" else "dwg"
    return "reserva" if getattr(elem, "desenho_tqs", None) else "sem"


def cobertura(edificio) -> dict[str, Cobertura]:
    """{tipo: Cobertura} de pilares, vigas, blocos, sapatas e lajes. Laje conta por planta (o TQS desenha a armadura
    das lajes de uma planta em ARP/ARN, não por laje): só as plantas com laje entram."""
    from estructo.tqs.trava import elemento_do_detalhe
    saida = {t: Cobertura(t) for t in TIPOS}
    documentos = getattr(edificio, "documentos", None) or []
    detalhados = set()
    for doc in documentos:
        try:
            achado = elemento_do_detalhe(edificio, doc)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if achado is not None:
            detalhados.add(id(achado[1]))

    def contar(tipo, elem, nome):
        c = saida[tipo]
        c.total += 1
        o = _origem(elem)
        if o == "sem":
            c.sem.append(nome)
        else:
            setattr(c, o, getattr(c, o) + 1)
            if o != "reserva" and documentos and id(elem) not in detalhados:
                c.sem_detalhe.append(nome)
    for p in edificio.pilares:
        contar("pilar", p, p.nome)
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            contar("viga", v, f"{v.nome} ({pav.nome})")
        for b in getattr(pav, "blocos", None) or ():
            contar("bloco", b, f"{b.nome} ({pav.nome})")
        for s in getattr(pav, "sapatas", None) or ():
            contar("sapata", s, f"{s.nome} ({pav.nome})")
        if getattr(pav, "lajes", None):
            c = saida["laje"]
            c.total += 1
            if getattr(pav, "armadura_lajes_tqs", None):
                c.dwg += 1
            else:
                c.sem.append(pav.nome)
    return saida


# --- 2. Posições contra a tabela de ferros do TQS -------------------------------------------------------------------
@dataclass
class PosicoesElemento:
    tipo: str
    nome: str
    posicoes: int                       # linhas da tabela do TQS do elemento
    divergentes: int                    # posições (N) que não conferem, inclusive as que só um dos lados tem
    mensagens: tuple[str, ...] = ()
    peso_tqs: float | None = None       # kgf do elemento no resumo da listagem (None sem resumo)
    peso_desenho: float = 0.0           # kg das barras importadas, sem perdas

    @property
    def peso_confere(self) -> bool | None:
        if self.peso_tqs is None:
            return None
        return abs(self.peso_tqs - self.peso_desenho) <= tf.TOLERANCIA_KGF


def _agrupar(edificio) -> dict[tuple, tuple]:
    """{(tipo, id do elemento, face): (achada, nome, [documentos])} dos detalhes gravados com armadura do TQS."""
    grupos: dict[tuple, tuple] = {}
    for doc in getattr(edificio, "documentos", None) or []:
        try:
            achada = armadura_do_detalhe(edificio, doc)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if achada is None:
            continue
        el = achada.elemento
        k = (achada.tipo, getattr(el, "id", ""), achada.face)
        if k not in grupos:
            nome = doc.nome if achada.tipo == "laje" else el.nome
            grupos[k] = (achada, nome, [])
        grupos[k][2].append(doc)
    return grupos


def _peso(docs) -> tuple[float, dict[tuple[str, float], float]]:
    total, por = 0.0, {}
    for d in docs:
        for ln in rf.resumo(d, perdas=0.0).linhas:
            k = (ln.aco, float(str(ln.bitola).replace(",", ".")))
            por[k] = por.get(k, 0.0) + ln.peso_kgf
            total += ln.peso_kgf
    return total, por


def posicoes(edificio) -> tuple[list[PosicoesElemento], list[str]]:
    """(uma linha por elemento com a tabela de ferros do TQS, nomes dos elementos com armadura do TQS sem tabela)."""
    from estructo.tqs.conferencia import conferir_tabela
    saida, sem_tabela = [], []
    for achada, nome, docs in _agrupar(edificio).values():
        tabela = achada.dados.get("tabela")
        resumo = achada.dados.get("resumo")
        peso, _ = _peso(docs)
        if tabela is None:
            sem_tabela.append(nome)
            continue
        try:
            divs = conferir_tabela(nome, docs, tabela)
        except (ValueError, KeyError, TypeError, AttributeError) as erro:
            saida.append(PosicoesElemento(achada.tipo, nome, len(tabela), len(tabela), (f"tabela ilegível: {erro}",)))
            continue
        marcas = {d.pos for d in divs if d.pos is not None}
        n_div = len(marcas) + sum(1 for d in divs if d.pos is None)
        saida.append(PosicoesElemento(achada.tipo, nome, len(tabela), n_div, tuple(d.mensagem for d in divs),
                                      resumo.get("peso") if resumo else None, peso))
    return saida, sorted(sem_tabela)


# --- 2. Resumo de aço da prancha por bitola -------------------------------------------------------------------------
@dataclass(frozen=True)
class BitolaPrancha:
    prancha: str
    aco: str
    bitola: float
    peso_tqs: float              # kgf da listagem
    peso_desenho: float          # kg das barras importadas dos elementos da prancha
    tolerancia: float            # D-797: 0,5 kgf + 0,5 m × massa da bitola, ao menos 1 kgf

    @property
    def confere(self) -> bool:
        return abs(self.peso_tqs - self.peso_desenho) <= self.tolerancia


def pranchas(edificio) -> tuple[list[BitolaPrancha], list[str]]:
    """(linhas por prancha, aço e bitola, pranchas sem conferência por faltar elemento). Só a prancha com todos os
    elementos importados entra (senão o desenho soma menos que a listagem)."""
    por_prancha: dict[str, list] = {}
    for achada, nome, docs in _agrupar(edificio).values():
        resumo = achada.dados.get("resumo")
        if resumo:
            por_prancha.setdefault(resumo["prancha"], []).append((resumo, nome, docs))
    linhas, incompletas = [], []
    for prancha, itens in sorted(por_prancha.items()):
        nomes = {r.get("nome", n) for r, n, _d in itens}
        faltam = [x for x in itens[0][0]["elementos"] if x not in nomes]
        if faltam:
            incompletas.append(f"{prancha}: faltam {', '.join(faltam)}")
            continue
        desenhado: dict[tuple[str, float], float] = {}
        for _r, _n, docs in itens:
            for k, v in _peso(docs)[1].items():
                desenhado[k] = desenhado.get(k, 0.0) + v
        listados = set()
        for aco, bit, _m, peso in itens[0][0]["bitolas"]:
            k = (tf.ACO_DO_TQS.get(aco, aco), float(bit))
            listados.add(k)
            linhas.append(BitolaPrancha(prancha, k[0], k[1], float(peso), desenhado.get(k, 0.0),
                                        tf.tolerancia_bitola_kgf(k[1])))
        for k in sorted(set(desenhado) - listados):
            linhas.append(BitolaPrancha(prancha, k[0], k[1], 0.0, desenhado[k], tf.tolerancia_bitola_kgf(k[1])))
    return linhas, incompletas


# --- 1. Fôrmas ------------------------------------------------------------------------------------------------------
@dataclass
class FormaPlanta:
    planta: str
    arquivo: str
    conferidos: dict[str, int]
    diferencas: dict[str, int]          # por tipo
    mensagens: list[str]
    erro: str = ""
    notas: list[str] = field(default_factory=list)      # T.10f: fôrma do TQS anterior ao modelo, DWG sem cotas


def formas(plantas_conferidas) -> list[FormaPlanta]:
    """Resumo por planta do `formas_dxf.conferir_edificio`."""
    saida = []
    for p in plantas_conferidas:
        c = p.conferencia
        difs: dict[str, int] = {}
        msgs = []
        if c is not None:
            for d in c.diferencas:
                difs[d.tipo] = difs.get(d.tipo, 0) + 1
                msgs.append(f"{d.tipo} {d.elemento}: {d.mensagem}")
        saida.append(FormaPlanta(p.planta, p.arquivo, dict(c.conferidos) if c else {}, difs, msgs, p.erro,
                                 list(getattr(c, "notas", ()) or ()) if c else []))
    return saida


# --- Relatório ------------------------------------------------------------------------------------------------------
def _pct(x: float) -> str:
    return f"{100 * x:.1f} %".replace(".", ",")


def _kg(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def relatorio(nome: str, fp: list[FormaPlanta], cob: dict[str, Cobertura], pos: list[PosicoesElemento],
              sem_tabela: list[str], bit: list[BitolaPrancha], incompletas: list[str], medidas: dict | None = None,
              avisos_importacao: list[str] | None = None) -> str:
    """O relatório do aceite em Markdown (um por edifício)."""
    L = [f"# Aceite G11T: {nome}", ""]
    L += ["Tolerâncias usadas: fôrma 1 mm (TOLERANCIAS v1, item 1; D-798); posição com aço, ø e quantidade exatos e "
          "C ± 1 cm (itens 15 e 16); peso do elemento ± 1 kgf e por bitola 0,5 kgf + 0,5 m × massa nominal, ao menos "
          "1 kgf (D-797, resolução da listagem do TQS).", ""]
    # 1. fôrmas
    L += ["## 1. Fôrmas (planta do Estructo × FOR do TQS)", "",
          "| Planta | Arquivo | Conferidos | Diferenças |", "|---|---|---|---|"]
    for f in fp:
        conf = ", ".join(f"{k} {v}" for k, v in sorted(f.conferidos.items())) or "—"
        dif = f.erro or (", ".join(f"{k} {v}" for k, v in sorted(f.diferencas.items())) or "0")
        L.append(f"| {f.planta} | {f.arquivo or '—'} | {conf} | {dif} |")
    total_dif = sum(sum(f.diferencas.values()) for f in fp)
    L += ["", f"Total de diferenças de fôrma: **{total_dif}**.", ""]
    notas = [(f.planta, n) for f in fp for n in f.notas if "anterior ao" in n]
    if notas:
        L += ["Fôrmas do TQS mais antigas que o modelo (as diferenças podem ser alterações feitas depois da fôrma):", ""]
        L += [f"- {planta}: {n}" for planta, n in notas] + [""]
    for f in fp:
        if f.mensagens:
            L.append(f"<details><summary>{f.planta}: {len(f.mensagens)} diferença(s)</summary>\n")
            L += [f"- {m}" for m in f.mensagens]
            L += ["", "</details>", ""]
    # 2. armaduras
    L += ["## 2. Armaduras", "", "### 2.1 Origem da armadura e fração na reserva, por tipo", "",
          "| Tipo | Total | DWG nativo | DXF em ferros | Reserva (desenho) | Sem armadura do TQS | Fração na reserva "
          "| Lidos e sem detalhe |", "|---|---|---|---|---|---|---|---|"]
    for t in TIPOS:
        c = cob[t]
        if c.total:
            L.append(f"| {ROTULOS[t]} | {c.total} | {c.dwg} | {c.dxf_ferros} | {c.reserva} | {len(c.sem)} | "
                     f"{_pct(c.fracao_reserva)} | {len(c.sem_detalhe)} |")
    for t in TIPOS:
        if cob[t].sem:
            L.append(f"\nSem armadura do TQS ({ROTULOS[t].lower()}): {', '.join(cob[t].sem)}.")
        if cob[t].sem_detalhe:
            L.append(f"\nArmadura do TQS lida e sem detalhe, não se desenha ({ROTULOS[t].lower()}): "
                     f"{', '.join(cob[t].sem_detalhe)}.")
    n_pos = sum(p.posicoes for p in pos)
    n_div = sum(p.divergentes for p in pos)
    el_ok = sum(1 for p in pos if p.divergentes == 0)
    L += ["", "### 2.2 Posições × tabela de ferros do TQS (`_TB.LST`)", "",
          f"{len(pos)} elemento(s) com tabela: **{el_ok}** sem divergência; {n_pos} posições, **{n_div}** "
          "divergente(s).", ""]
    if sem_tabela:
        L += [f"Com armadura do TQS e sem tabela na listagem: {', '.join(sem_tabela)}.", ""]
    divergentes = [p for p in pos if p.divergentes]
    if divergentes:
        L += ["| Elemento | Posições | Divergentes | Detalhe |", "|---|---|---|---|"]
        for p in divergentes:
            L.append(f"| {p.nome} ({p.tipo}) | {p.posicoes} | {p.divergentes} | {'; '.join(p.mensagens[:4])}"
                     + (" …" if len(p.mensagens) > 4 else "") + " |")
        L.append("")
    pesos = [p for p in pos if p.peso_confere is not None]
    ruins = [p for p in pesos if not p.peso_confere]
    L += [f"Peso por elemento no resumo do TQS: {len(pesos) - len(ruins)} de {len(pesos)} dentro de ± 1 kgf.", ""]
    if ruins:
        L += ["| Elemento | TQS (kgf) | Desenho (kg) |", "|---|---|---|"]
        L += [f"| {p.nome} | {_kg(p.peso_tqs)} | {_kg(p.peso_desenho)} |" for p in ruins]
        L.append("")
    L += ["### 2.3 Resumo de aço da prancha por bitola", ""]
    if bit:
        ok = sum(1 for b in bit if b.confere)
        L += [f"{ok} de {len(bit)} linhas (prancha × aço × bitola) dentro da tolerância.", "",
              "| Prancha | Aço | ø | TQS (kgf) | Desenho (kg) | Tolerância | Confere |", "|---|---|---|---|---|---|---|"]
        L += [f"| {b.prancha} | {b.aco} | {b.bitola:g} | {_kg(b.peso_tqs)} | {_kg(b.peso_desenho)} | "
              f"{_kg(b.tolerancia)} | {'sim' if b.confere else '**não**'} |" for b in bit]
        L.append("")
    else:
        L += ["Nenhuma prancha com o resumo completo.", ""]
    if incompletas:
        L += ["Pranchas sem conferência (elemento faltando): " + "; ".join(incompletas) + ".", ""]
    # 3 e 4
    if medidas:
        L += ["## 3. Emissão e 4. Tempo e ações", ""]
        for k, v in medidas.items():
            L.append(f"- {k}: {v}")
        L.append("")
    if avisos_importacao:
        L += ["## Avisos da importação", "", "<details><summary>" + f"{len(avisos_importacao)} aviso(s)</summary>\n"]
        L += [f"- {a}" for a in avisos_importacao]
        L += ["", "</details>", ""]
    return "\n".join(L)
