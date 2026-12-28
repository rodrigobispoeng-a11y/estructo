"""BP.4: parafusos, eletrodos e chumbadores do escritório. Sem Qt.

Cada um traz o que as verificações de ligação pedem dele e o catálogo de fábrica já tem:
- parafuso: fyb, fub e o maior diâmetro (NBR 8800, 6.3.3) e, para a ligação por atrito, a classe ASTM cuja protensão tabelada ele recebe
  (6.8.4.1 e Tabela 19); sem ela, só trabalha por contato;
- eletrodo: fw, a resistência mínima à tração do metal da solda (6.2.5);
- barra com gancho e haste química: fyb, fub e o maior diâmetro; no gancho, se a barra é nervurada; na química, a aderência da resina e o
  coeficiente de instalação da avaliação técnica (EN 1992-4);
- parabolt: a tabela da avaliação técnica do produto, uma linha por diâmetro.
Quem guarda e publica é `aco.biblioteca`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields

from estructo.aco import ancoragem as anc
from estructo.aco import ligacoes as lig
from estructo.aco import materiais as mt

PARAFUSO, ELETRODO, BARRA_GANCHO, HASTE_QUIMICA, PARABOLT = "Parafuso", "Eletrodo", "Chumbador com gancho", "Chumbador químico", "Parabolt"
TIPOS = (PARAFUSO, ELETRODO, BARRA_GANCHO, HASTE_QUIMICA, PARABOLT)
CHUMBADORES = {BARRA_GANCHO: anc.GANCHO, HASTE_QUIMICA: anc.QUIMICO, PARABOLT: anc.PARABOLT}
SEM_PROTENSAO = ""
PROTENSOES = {SEM_PROTENSAO: "Só por contato", "ASTM A325": "A do ASTM A325", "ASTM A490": "A do ASTM A490"}
# por linha do parabolt: (campo, rótulo, unidade), na ordem em que se guardam
COLUNAS = (("d", "Diâmetro", "mm"), ("hef", "Embutimento efetivo, hef", "mm"), ("furo", "Furo na placa", "mm"), ("nrk_s", "Tração do aço, NRk,s", "kN"),
           ("nrk_p", "Arrancamento sem fissura, NRk,p", "kN"), ("nrk_p_cr", "Arrancamento fissurado, NRk,p", "kN"), ("vrk_s", "Corte do aço, VRk,s", "kN"),
           ("m0", "Momento do aço, M0Rk,s", "N·m"), ("ccr_sp", "Borda do fendilhamento, ccr,sp", "mm"), ("smin", "Espaçamento mínimo", "mm"),
           ("cmin", "Borda mínima", "mm"), ("hmin", "Altura mínima do bloco", "mm"), ("gama_ms_n", "Coeficiente do aço na tração, γMs", ""),
           ("gama_ms_v", "Coeficiente do aço no corte, γMs", ""))


@dataclass(frozen=True)
class Meio:
    """`fub` é o fw no eletrodo. Tensões em MPa, medidas em mm. `d_max` zero: sem limite."""
    nome: str
    tipo: str = PARAFUSO
    fyb: float = 0.0
    fub: float = 0.0
    d_max: float = 0.0
    protensao: str = SEM_PROTENSAO
    nervurada: bool = False
    tau: tuple[float, float] = (0.0, 0.0)                    # sem fissura e fissurado
    gama_inst: float = 0.0
    medidas: tuple[tuple[float, ...], ...] = ()

    def __post_init__(self) -> None:                         # do arquivo vêm listas
        if isinstance(self.tau, list):
            object.__setattr__(self, "tau", tuple(self.tau))
        if isinstance(self.medidas, list):
            object.__setattr__(self, "medidas", tuple(tuple(x) if isinstance(x, list) else x for x in self.medidas))


def _numeros(valores) -> bool:
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0 for v in valores)


def problemas(m: Meio) -> str:
    """O motivo de as medidas não servirem; vazio se servem. O nome é conferido por `aco.biblioteca`."""
    if m.tipo not in TIPOS:
        return f"tipo de meio de ligação desconhecido: {m.tipo}"
    if not isinstance(m.tau, tuple) or len(m.tau) != 2 or not isinstance(m.medidas, tuple) or not isinstance(m.nervurada, bool) \
            or not _numeros((m.fyb, m.fub, m.d_max, m.gama_inst, *m.tau)):
        return "há um valor inválido"
    if m.tipo == ELETRODO:
        return "" if 350 <= m.fub <= 1000 else "fw vai de 350 a 1000 MPa"
    if m.tipo == PARABOLT:
        return _problemas_do_parabolt(m.medidas)
    if not 180 <= m.fyb <= 1300:
        return "fyb vai de 180 a 1300 MPa"
    if not m.fyb < m.fub <= 1500:
        return "fub tem de ser maior que fyb, até 1500 MPa"
    if m.d_max and m.d_max < 6:
        return "o maior diâmetro é de ao menos 6 mm; zero é sem limite"
    if m.tipo == PARAFUSO:
        if m.protensao not in PROTENSOES:
            return "protensão desconhecida"
        if m.protensao and (m.fub < (c := lig.classe_de_fabrica(m.protensao)).fub or m.fyb < c.fyb):
            return f"a protensão do {m.protensao} pede fyb de ao menos {c.fyb:.0f} MPa e fub de ao menos {c.fub:.0f} MPa"
        return ""
    if m.fub > 1000:
        return "a EN 1992-4 só vale para chumbador com fuk até 1000 MPa"
    if m.tipo == HASTE_QUIMICA:
        if any(m.tau) and not 0 < m.tau[1] <= m.tau[0]:
            return "a aderência no concreto fissurado tem de ser positiva e não maior que a do concreto sem fissura"
        if m.gama_inst and not 1.0 <= m.gama_inst <= 1.4:
            return "o coeficiente de instalação vai de 1,0 a 1,4"
    return ""


def _problemas_do_parabolt(medidas) -> str:
    if not medidas:
        return "informe ao menos um diâmetro do parabolt"
    if any(not isinstance(x, tuple) or len(x) != len(COLUNAS) or not _numeros(x) for x in medidas):
        return "a tabela do parabolt tem um valor inválido"
    diametros = [x[0] for x in medidas]
    if len(set(diametros)) != len(diametros):
        return "há dois diâmetros iguais na tabela do parabolt"
    for x in medidas:
        v = dict(zip((c for c, _r, _u in COLUNAS), x))
        d = f"{x[0]:g} mm".replace(".", ",")
        if vazio := next((r for c, r, _u in COLUNAS if not v[c]), ""):
            return f"parabolt de {d}: falta «{vazio}»" if v["d"] else "falta o diâmetro numa linha do parabolt"
        if v["furo"] <= v["d"]:
            return f"parabolt de {d}: o furo na placa tem de ser maior que o diâmetro"
        if v["nrk_p_cr"] > v["nrk_p"]:
            return f"parabolt de {d}: o arrancamento no concreto fissurado não passa do sem fissura"
        if v["hmin"] <= v["hef"]:
            return f"parabolt de {d}: a altura mínima do bloco tem de passar do embutimento"
        if v["gama_ms_n"] < 1.4 or v["gama_ms_v"] < 1.25:            # EN 1992-4, Tabela 4.1
            return f"parabolt de {d}: o coeficiente do aço é de ao menos 1,4 na tração e 1,25 no corte"
    return ""


def avisos(m: Meio) -> str:
    if m.tipo == PARAFUSO and m.fub > 1035:
        return "fub acima do ASTM A490, o mais resistente dos parafusos da NBR 8800, 6.3.3."
    if m.tipo == ELETRODO and all(abs(m.fub - fw) > 1 for fw in lig.ELETRODOS.values()):
        return "fw fora dos eletrodos da NBR 8800: use o valor garantido pelo fabricante."
    if m.tipo == HASTE_QUIMICA and not any(m.tau):
        return "Sem a aderência da resina, a calculadora parte dos valores mínimos, bem mais baixos que os do produto."
    return ""


def _classe(m: Meio) -> lig.ClasseParafuso:
    d_max = m.d_max or 100.0
    if m.tipo == PARABOLT:                                   # o aço vem na tabela; aqui só o nome do produto importa
        return lig.ClasseParafuso(m.nome, 400, 500, max(x[0] for x in m.medidas))
    return lig.ClasseParafuso(m.nome, m.fyb, m.fub, d_max, m.protensao, m.nervurada)


def publicar(meios) -> None:
    """Os próprios passam a existir para as contas e as listas. Só `aco.biblioteca` chama."""
    meios = list(meios)
    mt.definir_nomes_dos_meios({mt.PARAFUSOS: tuple(m.nome for m in meios if m.tipo == PARAFUSO), mt.ELETRODOS: tuple(m.nome for m in meios if m.tipo == ELETRODO),
                                mt.CHUMBADORES: tuple(m.nome for m in meios if m.tipo in CHUMBADORES)})
    lig.definir_proprios([_classe(m) for m in meios if m.tipo == PARAFUSO], {m.nome: float(m.fub) for m in meios if m.tipo == ELETRODO})
    anc.definir_proprios([anc.ChumbadorProprio(CHUMBADORES[m.tipo], _classe(m), m.tau if m.tipo == HASTE_QUIMICA and any(m.tau) else None,
                                               m.gama_inst or None,
                                               {float(x[0]): anc.Parabolt(x[1], x[2], x[3], (x[4], x[5]), *x[6:12], x[12:]) for x in sorted(m.medidas)}
                                               if m.tipo == PARABOLT else {})
                          for m in meios if m.tipo in CHUMBADORES])


def nomes_de_fabrica() -> tuple[str, ...]:
    """Os que um próprio não pode repetir."""
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import pecas_soldadas as ps
    from estructo.aco import parafusos_transpasse as pt
    return tuple(dict.fromkeys((*(c.nome for c in lig.CLASSES), *lig.ELETRODOS, *(a.nome for t in anc.ACOS.values() for a in t), *lgm.CLASSES.de_fabrica,
                                *lgm.CLASSES_DE_CHUMBADOR.de_fabrica, *ps.ELETRODOS.de_fabrica, *pt.CLASSES)))


def que_valem() -> list[tuple[str, str]]:
    """(tipo, nome) de cada um, de fábrica ou próprio. O chumbador da NBR 8800 sai sem tipo, porque não se copia."""
    tipos = {v: k for k, v in CHUMBADORES.items()}
    return [(PARAFUSO, c.nome) for c in lig.classes()] + [(ELETRODO, n) for n in lig.eletrodos()] + [
        (tipos.get(t, ""), a.nome) for t in anc.TIPOS for a in (anc.acos_do(t) if t in anc.ACOS else (anc.A36,))]


def de_fabrica(tipo: str, nome: str, livre: str) -> Meio:
    """Cópia, com o nome `livre`, de um item de fábrica para o usuário editar."""
    if tipo == ELETRODO:
        return Meio(livre, ELETRODO, fub=lig.ELETRODOS[nome])
    if tipo == PARABOLT:
        return Meio(livre, PARABOLT, gama_inst=1.2, medidas=tuple((d, q.hef, q.furo, q.nrk_s, *q.nrk_p, q.vrk_s, q.m0, q.ccr_sp, q.smin, q.cmin, q.hmin, *q.gama_ms)
                                                                  for d, q in anc.PARABOLTS.items()))
    if tipo == PARAFUSO:
        c = lig.classe_de_fabrica(nome)
        return Meio(livre, PARAFUSO, c.fyb, c.fub, c.d_max if c.d_max < 100 else 0.0, next((k for k in PROTENSOES if k and nome.startswith(k)), "")
                    if c.fub >= 825 else SEM_PROTENSAO)
    c = next(a for a in anc.ACOS[CHUMBADORES[tipo]] if a.nome == nome)
    return Meio(livre, tipo, c.fyb, c.fub, c.d_max if c.d_max < 100 else 0.0, nervurada=c.nervurada)


CAMPOS = tuple(f.name for f in fields(Meio))
