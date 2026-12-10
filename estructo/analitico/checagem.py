"""K.6: checagem do modelo analítico sem solver (docs/analise/MODELO-ANALITICO.md, seção 10; PLANEJAMENTO, "malha
aparentemente limpa passa por checagem de conectividade e mecanismos" e "o programa impede vínculos redundantes ou
mestres que unam torres indevidamente").

Lê só o contrato (`AnalysisSnapshot`): serve ao pórtico, à grelha e a qualquer snapshot futuro. Sem Qt, sem solver,
sem matriz de rigidez. O que se acha aqui é topologia; mecanismos que só a matriz revela (geométricos, mau
condicionamento) ficam para o G04 (D-90).

Achados, cada um ligado ao elemento físico de origem (primeira origem do objeto):
- erro  K6-REFERENCIA          barra, vínculo, offset, carga ou diafragma apontando para objeto que não existe
- erro  K6-NO-SOLTO            nó sem barra nem casca (o mestre de diafragma conta como ligado)
- erro  K6-BARRA-CURTA         trecho deformável (entre os offsets) de comprimento ≤ TOL; o elo rígido pode ser nulo
- aviso K6-BARRA-SEM-LIGACAO   barra cujos dois nós não tocam outra barra, diafragma nem apoio
- erro  K6-SEM-APOIO           grupo conexo sem nenhum vínculo (mecanismo de corpo rígido)
- aviso K6-DESCONEXO           mais de um grupo conexo no snapshot
- aviso K6-NOS-SOBREPOSTOS     nós distintos no mesmo ponto (≤ TOL) sem barra entre eles (salvo os apoiados pelo
                               mesmo elemento: na grelha cada viga tem nó e vínculo próprios no pilar, G7)
- erro  K6-NO-ROTULADO         todas as barras do nó liberam as três rotações ali, sem mola, e nenhum vínculo prende
                               as rotações ativas do nó: a rotação do nó não tem rigidez
- erro  K6-VINCULO-DUPLO       dois vínculos no mesmo nó
- aviso K6-VINCULO-VAZIO       vínculo sem restrição, sem mola e sem regra
- aviso K6-VINCULO-REDUNDANTE  mola num GL que o mesmo vínculo já prende
- aviso K6-VINCULO-GL-INATIVO  restrição ou mola num GL que o nó não tem (ex.: UX na grelha)
- erro  K6-DIAFRAGMA-ESCRAVO-PRESO  escravo com restrição num GL do diafragma (restrição contraditória com o mestre)
- erro  K6-DIAFRAGMA-DOIS-MESTRES   escravo em dois diafragmas
- erro  K6-DIAFRAGMA-CORPOS    escravo de outro corpo (mestre unindo torres)
- erro  K6-DIAFRAGMA-MESTRE    mestre que também é escravo, ou que tem barra ou vínculo (o mestre não tem rigidez)

S.7b1: a casca (4 nós) liga os seus nós como as barras ligam os delas (conectividade, apoio, nó solto, sobrepostos,
rótula: o nó com casca tem rigidez de rotação por ela); referência de casca a nó ou material inexistente é erro. A
casca com apoio elástico nas duas direções (kh e kv > 0; S.7b2, base do muro no solo) apoia os seus nós.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace

from estructo.analitico import contrato as ct
from estructo.geometria.poligonos import TOL

ROTACOES = (3, 4, 5)        # RX, RY, RZ nos GLs (UX, UY, UZ, RX, RY, RZ)


def _elemento(objeto) -> str:
    origem = getattr(objeto, "origem", ()) or ()
    return origem[0].elemento_id if origem else ""


class _Checagem:
    def __init__(self, s: ct.AnalysisSnapshot):
        self.s = s
        self.diag: list[ct.Diagnostico] = []
        self.nos = {n.id: n for n in s.nos}
        self.secoes = {x.id for x in s.secoes}
        self.materiais = {x.id for x in s.materiais}
        self.offsets = {o.id: o for o in s.offsets}
        self.barras = {b.id: b for b in s.barras}

    def erro(self, codigo, msg, obj=None):
        self.diag.append(ct.Diagnostico("erro", codigo, msg, _elemento(obj) if obj is not None else ""))

    def aviso(self, codigo, msg, obj=None):
        self.diag.append(ct.Diagnostico("aviso", codigo, msg, _elemento(obj) if obj is not None else ""))

    # --- referências ---------------------------------------------------------------------------------------------
    def referencias(self) -> None:
        self.validas = []
        for b in self.s.barras:
            ok = True
            for papel, no in (("nó i", b.no_i), ("nó j", b.no_j)):
                if no not in self.nos:
                    self.erro("K6-REFERENCIA", f"barra {b.id}: {papel} {no} não existe", b)
                    ok = False
            if b.tipo != "elo_rigido" or b.secao_id:
                if b.secao_id not in self.secoes:
                    self.erro("K6-REFERENCIA", f"barra {b.id}: seção {b.secao_id!r} não existe", b)
            if b.tipo != "elo_rigido" or b.material_id:
                if b.material_id not in self.materiais:
                    self.erro("K6-REFERENCIA", f"barra {b.id}: material {b.material_id!r} não existe", b)
            for off in (b.offset_i, b.offset_j):
                if off is not None and off not in self.offsets:
                    self.erro("K6-REFERENCIA", f"barra {b.id}: offset {off} não existe", b)
                    ok = False
            if ok:
                self.validas.append(b)
        for o in self.s.offsets:
            if o.no_analitico not in self.nos:
                self.erro("K6-REFERENCIA", f"offset {o.id}: nó {o.no_analitico} não existe")
        for v in self.s.vinculos:
            if v.no not in self.nos:
                self.erro("K6-REFERENCIA", f"vínculo {v.id}: nó {v.no} não existe", v)
        for c in self.s.cargas:
            if c.barra_id not in self.barras:
                self.erro("K6-REFERENCIA", f"carga {c.id}: barra {c.barra_id} não existe", c)
        for d in self.s.diafragmas:
            for no in (d.mestre, *d.escravos):
                if no not in self.nos:
                    self.erro("K6-REFERENCIA", f"diafragma {d.id}: nó {no} não existe", d)
        self.cascas = []
        for c in self.s.cascas:
            faltam = [no for no in c.nos if no not in self.nos]
            for no in faltam:
                self.erro("K6-REFERENCIA", f"casca {c.id}: nó {no} não existe", c)
            if c.material_id not in self.materiais:
                self.erro("K6-REFERENCIA", f"casca {c.id}: material {c.material_id!r} não existe", c)
            if not faltam:
                self.cascas.append(c)
        # arestas que ligam nós: as barras válidas e os lados das cascas
        self.arestas = [(b.no_i, b.no_j, b) for b in self.validas] + \
            [(c.nos[k], c.nos[(k + 1) % 4], c) for c in self.cascas for k in range(4)]
        self.vinculos = [v for v in self.s.vinculos if v.no in self.nos]
        self.diafragmas = [d for d in self.s.diafragmas if all(n in self.nos for n in (d.mestre, *d.escravos))]

    # --- barras --------------------------------------------------------------------------------------------------
    def comprimentos(self) -> None:
        for b in self.validas:
            if b.tipo == "elo_rigido":
                continue
            ni, nj = self.nos[b.no_i], self.nos[b.no_j]
            oi = self.offsets[b.offset_i].vetor if b.offset_i else (0.0, 0.0, 0.0)
            oj = self.offsets[b.offset_j].vetor if b.offset_j else (0.0, 0.0, 0.0)
            pi = (ni.x + oi[0], ni.y + oi[1], ni.z + oi[2])
            pj = (nj.x + oj[0], nj.y + oj[1], nj.z + oj[2])
            eixo = (nj.x - ni.x, nj.y - ni.y, nj.z - ni.z)
            trecho = tuple(b_ - a_ for a_, b_ in zip(pi, pj))
            L = math.dist(pi, pj)
            # trecho invertido: os offsets passaram um do outro, o trecho aponta para trás do eixo entre nós (mais de
            # 120°). Quase perpendicular não é cruzamento: é o nó do pilar ao lado da ponta da viga (pilar largo, nó
            # fora do eixo dela; OBRA-4, V27 da fundação, 06/12/2026, D-1260)
            ne = math.hypot(*eixo)
            invertido = ne > TOL and sum(a * c for a, c in zip(eixo, trecho)) <= -0.5 * ne * L
            if invertido and L > TOL and max(_afastamento(n, pi, trecho, L) for n in (ni, nj)) > max(0.5 * L, 0.5):
                # D-1421: um dos nós longe da linha do trecho (mais de meio trecho e de 0,5 m) é o nó de um pilar não
                # convexo do outro lado da abertura (Botanique, V1030 nas abas do P13 em U, como a barra 13414 do
                # pórtico do TQS), não offsets que passaram um do outro, que ficam na linha da viga
                invertido = False
            if L <= TOL or invertido:
                self.erro("K6-BARRA-CURTA", f"barra {b.id}: trecho deformável de {L:.4f} m"
                          + (" com os offsets cruzados" if invertido and L > TOL else ""), b)

    # --- conectividade -------------------------------------------------------------------------------------------
    def conectividade(self) -> None:
        def particao(com_diafragma: bool):
            pai = {n: n for n in self.nos}

            def raiz(n):
                while pai[n] != n:
                    pai[n] = pai[pai[n]]
                    n = pai[n]
                return n
            for a, b, _o in self.arestas:
                pai[raiz(a)] = raiz(b)
            if com_diafragma:
                for d in self.diafragmas:
                    for e in d.escravos:
                        pai[raiz(d.mestre)] = raiz(e)
            return raiz

        grau = defaultdict(int)
        for a, b, _o in self.arestas:
            grau[a] += 1
            grau[b] += 1
        ligados_dia = {n for d in self.diafragmas for n in (d.mestre, *d.escravos)}
        apoiados = {v.no for v in self.vinculos} | {n for c in self.cascas if all(k > 0 for k in c.apoio_elastico) for n in c.nos}
        mestres = {d.mestre for d in self.diafragmas}
        for n in sorted(self.nos):
            if grau[n] == 0 and n not in mestres:
                self.erro("K6-NO-SOLTO", f"nó {n} sem barra nem casca", self.nos[n])
        for b in self.validas:
            soltos = [n for n in (b.no_i, b.no_j) if grau[n] == 1 and n not in ligados_dia and n not in apoiados]
            if len(soltos) == 2 or (b.no_i == b.no_j and soltos):
                self.aviso("K6-BARRA-SEM-LIGACAO", f"barra {b.id}: não toca outra barra, diafragma nem apoio", b)
        # apoio: só pelas barras. O diafragma prende UX, UY e RZ no plano, não a flexão vertical nem o UZ (seção 6.2;
        # portico.conferir_conectividade), então um grupo ligado ao resto só pelo diafragma continua sem apoio.
        raiz = particao(False)
        grupos = defaultdict(list)
        for n in self.nos:
            if grau[n]:
                grupos[raiz(n)].append(n)
        com_apoio = {raiz(n) for n in apoiados}
        for r, membros in sorted(grupos.items(), key=lambda kv: min(kv[1])):
            if r not in com_apoio:
                barras = [o for a, _b, o in self.arestas if raiz(a) == r]
                nomes = sorted({_elemento(b) for b in barras} - {""})
                self.erro("K6-SEM-APOIO", f"grupo de {len(membros)} nó(s) sem caminho por barras até um apoio "
                          "(mecanismo): " + ", ".join(nomes[:8]) + ("…" if len(nomes) > 8 else ""),
                          min(barras, key=lambda b: (_elemento(b), b.id)))
        # desconexão: o diafragma liga os grupos (é uma ligação, ainda que só no plano)
        raiz_d = particao(True)
        conexos = {raiz_d(n) for n in self.nos if grau[n] or n in mestres}
        if len(conexos) > 1:
            self.aviso("K6-DESCONEXO", f"{len(conexos)} grupos de barras sem ligação entre si (confira juntas e "
                       "encontros; cada corpo é um edifício, D-82)")

    def sobrepostos(self) -> None:
        mestres = {d.mestre for d in self.diafragmas}
        ligados = {frozenset((a, b)) for a, b, _o in self.arestas}
        celula = defaultdict(list)
        passo = max(TOL * 10, 1e-6)
        for n in self.nos.values():
            if n.id in mestres:
                continue                  # o mestre fica no centroide e pode cair sobre um nó (não é barra)
            celula[(round(n.x / passo), round(n.y / passo), round(n.z / passo))].append(n)
        apoio_de = defaultdict(set)           # nó → elementos físicos dos vínculos dele
        for v in self.vinculos:
            apoio_de[v.no] |= {o.elemento_id for o in v.origem}
        vistos = set()
        for (cx, cy, cz), lista in celula.items():
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        for a in lista:
                            for b in celula.get((cx + dx, cy + dy, cz + dz), ()):
                                par = frozenset((a.id, b.id))
                                if a.id >= b.id or par in vistos or par in ligados:
                                    continue
                                if apoio_de[a.id] & apoio_de[b.id]:
                                    continue      # cada viga com nó e vínculo próprios no mesmo pilar (G7, D-52)
                                if math.dist((a.x, a.y, a.z), (b.x, b.y, b.z)) <= TOL:
                                    vistos.add(par)
                                    extra = "" if a.corpo == b.corpo else f" (corpos {a.corpo} e {b.corpo})"
                                    self.aviso("K6-NOS-SOBREPOSTOS", f"nós {a.id} e {b.id} no mesmo ponto sem barra "
                                               f"entre eles{extra}", a)

    # --- mecanismos previsíveis ----------------------------------------------------------------------------------
    def rotulas(self) -> None:
        pontas = defaultdict(list)            # nó → [(liberações, mola)]
        for b in self.validas:
            pontas[b.no_i].append((b.liberacoes_i, b.mola_i))
            pontas[b.no_j].append((b.liberacoes_j, b.mola_j))
        vinc = defaultdict(list)
        for v in self.vinculos:
            vinc[v.no].append(v)
        com_casca = {n for c in self.cascas for n in c.nos}
        for n, lista in sorted(pontas.items()):
            if n in com_casca:
                continue                      # a casca dá rigidez de rotação ao nó
            no = self.nos[n]
            ativas = [k for k in ROTACOES if no.gl_ativos[k]]
            if not ativas:
                continue
            # a mola de rotação segura o nó; o trecho P1 (S.3f) não: é barra, e a liberação fica na ponta de fora dele
            if any((m is not None and not m.comprimento) or not all(lib[k] for k in ROTACOES) for lib, m in lista):
                continue
            presas = set()
            for v in vinc[n]:
                presas |= {k for k in ROTACOES if v.restricoes[k]}
                presas |= {ct.GLS.index(g) for g, _r in v.molas}
                if v.mola_regra is not None:
                    presas |= set(ROTACOES)
            if not set(ativas) <= presas:
                self.erro("K6-NO-ROTULADO", f"nó {n}: todas as {len(lista)} barra(s) liberam as rotações nele e nenhum "
                          "vínculo as prende (mecanismo)", no)

    # --- vínculos e diafragmas -----------------------------------------------------------------------------------
    def vinculos_(self) -> None:
        por_no = defaultdict(list)
        for v in self.vinculos:
            por_no[v.no].append(v)
        for n, lista in sorted(por_no.items()):
            if len(lista) > 1:
                self.erro("K6-VINCULO-DUPLO", f"nó {n}: {len(lista)} vínculos ({', '.join(sorted(v.id for v in lista))})",
                          lista[0])
        for v in self.vinculos:
            no = self.nos[v.no]
            com_mola = {g for g, _r in v.molas}
            if not any(v.restricoes) and not v.molas and v.mola_regra is None:
                self.aviso("K6-VINCULO-VAZIO", f"vínculo {v.id}: nada preso, sem mola e sem regra", v)
            dup = sorted(g for g in com_mola if v.restricoes[ct.GLS.index(g)])
            if dup:
                self.aviso("K6-VINCULO-REDUNDANTE", f"vínculo {v.id}: mola em GL já preso ({', '.join(dup)})", v)
            inativos = sorted({ct.GLS[k] for k in range(6) if v.restricoes[k] and not no.gl_ativos[k]}
                              | {g for g in com_mola if not no.gl_ativos[ct.GLS.index(g)]}, key=ct.GLS.index)
            if inativos:
                self.aviso("K6-VINCULO-GL-INATIVO", f"vínculo {v.id}: {', '.join(inativos)} não é GL do nó", v)

    def diafragmas_(self) -> None:
        vinc = {v.no: v for v in self.vinculos}
        mestre_de = defaultdict(list)
        grau = defaultdict(int)
        for b in self.validas:
            grau[b.no_i] += 1
            grau[b.no_j] += 1
        escravos_todos = {e for d in self.diafragmas for e in d.escravos}
        for d in self.diafragmas:
            if d.mestre in escravos_todos or grau[d.mestre] or d.mestre in vinc:
                self.erro("K6-DIAFRAGMA-MESTRE", f"diafragma {d.id}: o mestre {d.mestre} é escravo, tem barra ou "
                          "vínculo", d)
            gl = [ct.GLS.index(g) for g in d.gl]
            for e in d.escravos:
                mestre_de[e].append(d)
                v = vinc.get(e)
                if v is not None and any(v.restricoes[k] for k in gl):
                    self.erro("K6-DIAFRAGMA-ESCRAVO-PRESO", f"diafragma {d.id}: escravo {e} preso pelo vínculo {v.id} "
                              "num GL do diafragma (restrição contraditória)", d)
                if self.nos[e].corpo != d.corpo:
                    self.erro("K6-DIAFRAGMA-CORPOS", f"diafragma {d.id} (corpo {d.corpo}): escravo {e} do corpo "
                              f"{self.nos[e].corpo}", d)
        for e, lista in sorted(mestre_de.items()):
            if len(lista) > 1:
                self.erro("K6-DIAFRAGMA-DOIS-MESTRES", f"nó {e} escravo de {len(lista)} diafragmas", lista[0])


def checar(snapshot: ct.AnalysisSnapshot) -> tuple[ct.Diagnostico, ...]:
    """Achados da checagem sem solver, em ordem estável (gravidade, código, elemento, mensagem)."""
    c = _Checagem(snapshot)
    c.referencias()
    c.comprimentos()
    c.conectividade()
    c.sobrepostos()
    c.rotulas()
    c.vinculos_()
    c.diafragmas_()
    return tuple(sorted(set(c.diag), key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))


def anexar(snapshot: ct.AnalysisSnapshot, omitir: tuple[str, ...] = ()) -> ct.AnalysisSnapshot:
    """Soma os achados ao snapshot (sem repetir os que já estão) e refaz o hash. `omitir`: códigos que o gerador já
    verificou com mensagem própria (ex.: nó solto e grupo sem apoio, que o K.2/K.3 dão com os nomes dos elementos)."""
    novos = [d for d in checar(snapshot) if d.codigo not in omitir and d not in snapshot.diagnosticos]
    if not novos:
        return snapshot
    todos = tuple(sorted(set(snapshot.diagnosticos) | set(novos),
                         key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    return ct.com_hash(replace(snapshot, diagnosticos=todos))


def _afastamento(no, p, trecho, L) -> float:
    """Distância (m) do nó à reta do trecho deformável (ponto `p`, direção `trecho` de comprimento L)."""
    d = (no.x - p[0], no.y - p[1], no.z - p[2])
    u = tuple(c / L for c in trecho)
    ao_longo = sum(a * b for a, b in zip(d, u))
    return math.sqrt(max(0.0, sum(c * c for c in d) - ao_longo * ao_longo))
