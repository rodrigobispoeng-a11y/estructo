"""Execução do processamento global do edifício (pedido do Eng. Rodrigo, 22/11/2026). Sem Qt.

«O dimensionamento do edifício sempre deve passar pelo processamento global; quero uma janela de progresso e
andamento.» Antes, cada Dimensionar (vigas, pilares, fundações) refazia o pórtico por conta própria e rodava na
linha da interface: a tela congelava minutos no edifício-modelo. Aqui fica a sequência do global, na ordem do plano
(`estructo.processamento.GRUPOS`), sem cálculo próprio (só chama os processamentos já validados de cada frente):

1. pórtico espacial: `aplicacoes.pilares_do_modelo.portico_resolvido`, resolvido UMA vez e entregue a pilares,
   sapatas e blocos (antes cada um resolvia o seu);
2. grelhas e vigas: `vigas.processamento.processar_pavimento` em cada planta com vigas;
3. pilares: `pilares.processamento.processar` com o pórtico pronto, lance a lance com andamento;
4. fundações: `fundacoes.sapatas.processamento.processar` e `fundacoes.blocos.processamento.processar`.

Quem chama (a janela de andamento) roda isto fora da linha da interface e recebe o andamento por `aviso`; o
cancelamento é cooperativo (`cancelar()` consultado entre os passos e a cada lance de pilar). Um passo que falha não
derruba os outros: o erro fica em `ResultadoGlobal.erros` e o passo seguinte roda (o pórtico que não monta deixa
pilares e fundações com o mesmo erro). Os resultados voltam ao modelo e à Central pela janela principal, na linha da
interface (comandos de domínio), nunca daqui.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

PORTICO, VIGAS, PILARES, SAPATAS, BLOCOS = "portico", "vigas", "pilares", "sapatas", "blocos"
TITULOS = {PORTICO: "Pórtico espacial", VIGAS: "Grelhas e vigas", PILARES: "Pilares", SAPATAS: "Sapatas",
           BLOCOS: "Blocos sobre estacas"}
# grupos do plano (estructo.processamento.CHAVES) → passos desta execução
DO_GRUPO = {"grelhas": (VIGAS,), "vigas": (VIGAS,), "portico": (PORTICO,), "pilares": (PORTICO, PILARES),
            "fundacoes": (PORTICO, SAPATAS, BLOCOS)}
ORDEM = (PORTICO, VIGAS, PILARES, SAPATAS, BLOCOS)
# grupos que o Dimensionar de cada aba manda ao global (o pórtico e as grelhas sempre entram)
DIMENSIONAR = {"vigas": ("formas", "grelhas", "portico", "vigas"),
               "pilares": ("formas", "grelhas", "portico", "pilares"),
               "fundacoes": ("formas", "grelhas", "portico", "fundacoes"),
               "sapatas": ("formas", "grelhas", "portico", "fundacoes"),
               "blocos": ("formas", "grelhas", "portico", "fundacoes")}


class Cancelado(Exception):
    """O usuário cancelou o processamento na janela de andamento."""


@dataclass(frozen=True)
class Andamento:
    passo: str            # PORTICO, VIGAS, ...
    feitos: int           # dentro do passo
    total: int            # dentro do passo (0 = indeterminado)
    texto: str
    estado: str = "rodando"     # "rodando", "ok", "erro", "pulado"
    fracao: float | None = None  # fração pronta do passo, quando mais fina que feitos/total (vigas: por viga)


@dataclass
class ResultadoGlobal:
    passos: tuple[str, ...]
    vigas: dict = field(default_factory=dict)            # id do pavimento → ProcessamentoGrelha
    erros_vigas: dict = field(default_factory=dict)      # id do pavimento → mensagem
    pilares: object = None                               # ProcessamentoPilares
    sapatas: object = None                               # ProcessamentoSapatas
    blocos: object = None                                # ProcessamentoBlocos
    avisos_portico: list = field(default_factory=list)
    erros: dict = field(default_factory=dict)            # passo → mensagem
    duracao: dict = field(default_factory=dict)          # passo → segundos
    cancelado: bool = False

    @property
    def ok(self) -> bool:
        return not self.cancelado and not self.erros and not self.erros_vigas


def passos_do_plano(edificio, grupos) -> tuple[str, ...]:
    """Os passos que rodam para os grupos escolhidos, só os que o edifício tem (planta sem vigas, edifício sem
    pilares ou sem sapatas/blocos ficam fora)."""
    tem = {VIGAS: any(p.vigas for p in edificio.pavimentos),
           PILARES: bool(edificio.pilares),
           SAPATAS: any(getattr(p, "sapatas", None) for p in edificio.pavimentos),
           BLOCOS: any(getattr(p, "blocos", None) for p in edificio.pavimentos)}
    escolhidos = {s for g in grupos for s in DO_GRUPO.get(g, ())}
    passos = [s for s in ORDEM if s in escolhidos and (s == PORTICO or tem[s])]
    if PORTICO in passos and not (set(passos) & {PILARES, SAPATAS, BLOCOS}) and not edificio.pilares:
        passos.remove(PORTICO)                   # sem pilares não há pórtico a montar
    return tuple(passos)


def executar(projeto, edificio, grupos, aviso: Callable[[Andamento], None] | None = None,
             cancelar: Callable[[], bool] | None = None, processos: int = 1) -> ResultadoGlobal:
    """Roda os passos do global para `grupos` (chaves de `estructo.processamento`). Devolve o `ResultadoGlobal`; com
    `cancelar()` verdadeiro, para no próximo ponto de checagem e marca `cancelado` (o que já ficou pronto volta)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.pilares import processamento as pp
    from estructo.vigas import processamento as pv

    passos = passos_do_plano(edificio, grupos)
    r = ResultadoGlobal(passos)

    def avisar(passo, feitos, total, texto, estado="rodando", fracao=None):
        if aviso is not None:
            aviso(Andamento(passo, feitos, total, texto, estado, fracao))

    def checar():
        if cancelar is not None and cancelar():
            raise Cancelado

    portico = None
    try:
        for passo in passos:
            checar()
            inicio = time.monotonic()
            if passo == PORTICO:
                avisar(passo, 0, 0, "Montando e resolvendo o pórtico espacial (casos e combinações)")
                try:
                    portico = pm.portico_resolvido(projeto, edificio, "processamento global")
                    r.avisos_portico = list(portico[3])
                except Exception as erro:            # noqa: BLE001 (o pórtico que não monta vira erro do passo)
                    r.erros[passo] = str(erro)
            elif passo == VIGAS:
                pavs = [p for p in edificio.pavimentos if p.vigas]
                n_pavs = len(pavs)
                for k, pav in enumerate(pavs):
                    checar()
                    avisar(passo, k, len(pavs), f"Grelha e vigas do pavimento {pav.nome}")

                    def por_viga(feitos, total, texto, k=k, pav=pav, n=n_pavs):
                        checar()
                        avisar(VIGAS, k, n, f"Pavimento {pav.nome} ({k + 1} de {n}): {texto}",
                               fracao=(k + feitos / max(total, 1)) / n)
                    try:
                        r.vigas[pav.id] = pv.processar_pavimento(projeto, edificio, pav.id, andamento=por_viga)
                    except Cancelado:
                        raise
                    except Exception as erro:        # noqa: BLE001 (uma planta que não fecha não para as outras)
                        r.erros_vigas[pav.id] = str(erro)
                avisar(passo, len(pavs), len(pavs), f"{len(r.vigas)} de {len(pavs)} pavimento(s) com vigas")
            elif PORTICO in r.erros:
                r.erros[passo] = f"pórtico não resolvido ({r.erros[PORTICO]})"
            elif passo == PILARES:
                def por_lance(feitos, total, passo=passo):
                    checar()
                    avisar(passo, feitos, total, f"Dimensionando os lances de pilar ({feitos} de {total})")
                avisar(passo, 0, 0, "Segunda ordem global e esforços dos lances")
                try:
                    r.pilares = pp.processar(projeto, edificio, processos=processos, portico=portico,
                                             andamento=por_lance)
                except Cancelado:
                    raise
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            elif passo == SAPATAS:
                avisar(passo, 0, 0, "Ações na fundação e cálculo das sapatas")
                try:
                    r.sapatas = ps.processar(projeto, edificio, portico=portico)
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            elif passo == BLOCOS:
                avisar(passo, 0, 0, "Ações na fundação e cálculo dos blocos sobre estacas")
                try:
                    r.blocos = pb.processar(projeto, edificio, portico=portico)
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            r.duracao[passo] = time.monotonic() - inicio
            falhou = passo in r.erros or (passo == VIGAS and r.erros_vigas)
            texto = r.erros.get(passo, "concluído")
            if passo == VIGAS and r.erros_vigas:
                nomes = {p.id: p.nome for p in edificio.pavimentos}
                texto = "grelha não resolvida em " + "; ".join(f"{nomes.get(k, k)} ({e})"
                                                             for k, e in r.erros_vigas.items())
            avisar(passo, 1, 1, texto, "erro" if falhou else "ok")
    except Cancelado:
        r.cancelado = True
    return r
