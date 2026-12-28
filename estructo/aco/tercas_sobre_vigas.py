"""MET.9y: os apoios das terças de perfil I nas vigas do edifício, com os esforços do pórtico (D-4073). Sem Qt.

O nó e as forças são os de `suportes_do_edificio`; a conta é a de `terca_sobre_viga`. Todos os apoios das terças de uma macro saem com o mesmo parafuso, o do
critério, e o mesmo enrijecedor: nenhum, na terça, ou na terça e na viga.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import ligacao_tipos as lt
from estructo.aco import terca_sobre_viga as tv
from estructo.aco import verificacao_edificio as ve
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.barras import NaoPrevisto, Passo
from estructo.aco.materiais import DIAMETROS
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.fabricacao import PARAFUSOS
from estructo.aco.secoes import secao
from estructo.aco.suporte_terca import NA_TERCA
from estructo.criterios.catalogo.metalicas import ENRIJECER_SEMPRE, SEM_ENRIJECEDOR
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_numero

ACO = "ASTM A36"
ASSENTA = 0.009                                  # m/m: até meio grau entre a mesa da terça e a da viga
SEGUE = 0.50                                     # m de terça além do apoio para ela contar como passando, como na macro
SO_EM_I = "a terça de perfil I se apoia pela mesa de baixo, e a conta só existe sobre viga ou banzo de perfil I de pé"
NAO_ASSENTA = "a mesa de baixo da terça não assenta na da viga: gire a terça com a inclinação da água"
NA_CUMEEIRA = "na cumeeira a mesa de baixo da terça não assenta nas duas águas: use uma terça de cada lado"
ALEM_DA_PONTA = "a mesa da terça cai além da ponta da viga: prolongue a viga ou afaste a terça da ponta"
NA_EMENDA = "o apoio da terça cairia na emenda de duas vigas: afaste um do outro"


@dataclass(frozen=True)
class SobreAViga:
    """O que a macro «Viga sobre o apoio» precisa para pôr no 3D a ligação calculada."""
    parafusos: object                            # `terca_do_edificio.Parafusos`: valem o diâmetro e a classe
    enrijecida: str
    lugares: tuple[tuple[str, tuple[str, ...]], ...]
    tipo: str
    montada: tv.Apoiada


def e_de_i(perfil: str) -> bool:
    return pf.perfil(perfil).forma == "I"


def conferir(n, emendadas: bool) -> None:
    """`n`: o `_NoDeApoio`. Recusa o que a mesa de baixo não alcança."""
    if n.viga is None:
        raise NaoPrevisto(SO_EM_I)
    if emendadas:
        raise NaoPrevisto(NA_CUMEEIRA if n.rampa[0] + n.rampa[1] > ASSENTA else NA_EMENDA)
    if max(map(abs, n.rampa)) > ASSENTA:
        raise NaoPrevisto(NAO_ASSENTA)
    if len({q.perfis[0].h for q in n.pontas}) > 1:
        raise NaoPrevisto("as duas terças do apoio têm alturas diferentes, e as mesas de cima delas não ficam no mesmo plano")
    if len({q.perfis for q in n.pontas}) > 1:
        raise NaoPrevisto("as duas terças do apoio são de perfis diferentes, e a conta só existe com o mesmo perfil dos dois lados")
    if min(n.ate_a_ponta) < n.pontas[0].perfis[0].b / 2 - 1e-3:
        raise NaoPrevisto(ALEM_DA_PONTA)


def furadas(n, leitor, no: str, vigas) -> dict[str, Verificacao]:
    """As terças e a viga na seção dos furos, com o momento que puxa a mesa furada e a tração. `vigas`: as barras dela no nó."""
    d, saida, altura = leitor.parafusos.diametro * 1000, {}, n.eixos[2]
    das_tercas = [(tv.TERCA_FURADA, b, 1) for b in leitor.j.chegam[no] if b.origem[0].elemento_id in {e.id for e in n.tercas}]
    for nome, b, mesa in (*das_tercas, *((tv.VIGA_FURADA, b, 0) for b in vigas)):
        if b.id not in leitor.onde:
            continue
        perfil = leitor.j.perfil[b.secao_id]
        s, aco, (k, i, f) = secao(perfil), leitor.v._aco_do(perfil), leitor.onde[b.id]  # noqa: SLF001
        esf = leitor.esforcos(k)[:, i if leitor.j.raiz(b.no_i) == no else f]
        # My positivo puxa a mesa de cima do perfil, que na barra girada de 180° é a de baixo
        em_cima = float(np.array(leitor.j.eixos[b.id][2], float) @ altura) > 0
        m = esf[:, 4] * (1.0 if em_cima else -1.0) * (1.0 if mesa == 0 else -1.0)
        uso, mrd, nrd = tv.secao_furada(s, aco, mesa if em_cima else 1 - mesa, _furo(d), esf[:, 0], m)
        c = int(uso.argmax())
        if uso[c] < 1e-6 or nome in saida and saida[nome].aproveitamento >= uso[c]:
            continue
        passos = [Passo("Tração", max(0.0, float(esf[c, 0])), "kN"), Passo("Nt,rd com os furos", nrd, "kN")]
        if math.isfinite(mrd):
            passos += [Passo("M que puxa a mesa furada", max(0.0, float(m[c])), "kN·m"), Passo("Mrd com os furos", mrd, "kN·m")]
        saida[nome] = Verificacao(nome, float(uso[c]), 1.0, "", float(uso[c]), leitor.nomes[c], f"Dois furos na mesa do {perfil}", None,
                                  "8800, 5.2.2 e 5.4.2.6", tuple(passos))
    return saida


def _furo(d: float) -> float:
    """mm: o que o 3D faz para o parafuso, ou o padrão."""
    return next((furo for x, furo, *_r in PARAFUSOS.values() if abs(x - d) < 0.1), d + 1.5)


def montar(n, enrijecida: str, leitor) -> tv.Apoiada:
    d = leitor.parafusos
    classe = d.classe.removeprefix("ISO ")
    terca = lt.Barra("Terça", n.pontas[0].perfis[0], leitor.v._aco_do(n.tercas[0].perfil))  # noqa: SLF001
    return tv.montar(terca, lt.Barra("Viga", n.viga, n.aco_da_viga), 1000 * d.diametro, classe, len(n.pontas) == 2, n.alem > SEGUE, enrijecida,
                     buscar_aco(ACO), _furo(1000 * d.diametro), 1000 * n.alem)


def verificar(n, enrijecida: str, leitor) -> dict[str, Verificacao]:
    """O momento em torno do eixo da viga fica na terça que passa; se ela não o aguenta, torce a viga, como na D-3777. Aí o momento da força ao longo da terça,
    até a mesa de baixo, fica nela ou passa pelos parafusos: vale o que der menos."""
    s, gira = montar(n, enrijecida, leitor), n.trecho is not None

    def conta(na_terca: bool, a_forca_fica: bool = True) -> dict[str, Verificacao]:
        no = tv.NoApoio(tuple(q.reserva for q in n.pontas), n.na_ponta, na_terca, a_forca_fica, 1000 * min(n.ate_a_ponta), tuple(1000 * x for x in n.vizinhas))
        return {**tv.verificar(s, *(n.forcas[:, :, q] for q in range(3)), n.nomes, no, n.da_calha), **n.furadas}
    r = conta(gira)
    if _maior(r) <= 1.0 or n.so_na_terca and NA_TERCA in r:
        return r
    contas = [r, conta(False)]
    try:
        contas.append(conta(False, False))
    except NaoPrevisto:                          # sem braço para os parafusos levarem o momento: valem as outras
        pass
    return min(contas, key=_maior)


def _maior(r: dict[str, Verificacao]) -> float:
    return max((q.aproveitamento for q in r.values()), default=0.0)


def opcoes(escolha: str) -> tuple[str, ...]:
    return {SEM_ENRIJECEDOR: (tv.SEM,), ENRIJECER_SEMPRE: (tv.NA_DE_CIMA, tv.NAS_DUAS)}.get(escolha, (tv.SEM, tv.NA_DE_CIMA, tv.NAS_DUAS))


def dimensionar(nos, quais: tuple[str, ...], leitor) -> tuple[str, list, list[dict], list[tuple[object, str]]]:
    """(o enrijecedor, os nós verificados, a conta de cada um, os outros com o motivo): a primeira opção em que todos passam, ou a que chega mais perto."""
    feitos, fora, melhor, porque = [], [], None, ""
    for n in nos:
        try:
            montar(n, tv.SEM, leitor)
            feitos.append(n)
        except NaoPrevisto as motivo:
            fora.append((n, str(motivo)))
    for opcao in quais:
        try:
            contas = [verificar(n, opcao, leitor) for n in feitos]
        except NaoPrevisto as motivo:
            porque = porque or str(motivo)
            continue
        pior = max(map(_maior, contas), default=0.0)
        if melhor is None or pior < melhor[0] - 1e-9:
            melhor = pior, opcao, contas
        if pior <= 1.0:
            break
    if melhor is None:
        return quais[0], [], [], [*fora, *((n, porque) for n in feitos)]
    return melhor[1], feitos, melhor[2], fora


def mostrar(nome: str, enrijecida: str, nos: list, contas: list[dict], leitor, tipo: str, sem_torcao=()) -> dict:
    """Os campos do `SuporteVerificado` de um grupo de apoios iguais."""
    pior, quem = {}, {}
    for n, r in zip(nos, contas, strict=True):
        for chave, q in r.items():
            if chave not in pior or q.aproveitamento > pior[chave].aproveitamento:
                pior[chave], quem[chave] = q, n
    verificacoes = ve._em_ordem(pior)  # noqa: SLF001
    n, d, s = quem[verificacoes[0].nome] if verificacoes else nos[0], leitor.parafusos, montar(nos[0], enrijecida, leitor)
    parafuso = next(x for x, y in DIAMETROS if abs(y - d.diametro) < 1e-9)
    p = s.parametros
    ligacao = f"4 parafusos {parafuso}" + ("" if enrijecida == tv.SEM else f", enrijecedor {enrijecida} de {p.assento.enrijecedor:.1f} mm".replace(".", ","))
    avisos = [f"A terça se apoia na viga pela mesa de baixo, com quatro parafusos {d.classe} de {parafuso}, a {2 * s.x:.0f} mm entre filas e {2 * s.y:.0f} mm entre colunas" +
              (", dois em cada terça." if s.duas else "."), f"Apoio mais solicitado: {' e '.join(e.nome for e in n.tercas)}."]
    if enrijecida == tv.SEM and tv.TOMBA in pior:
        avisos.append("Sem enrijecedor, a alma da terça trabalha dobrada para fora do plano, com a força da telha ao longo da viga.")
    elif enrijecida != tv.SEM:
        avisos.append(f"Chapas {ACO} de {p.assento.enrijecedor:.1f} mm dos dois lados da alma da terça".replace(".", ",") +
                      (f" e de {p.enrijecedores:.1f} mm na viga, embaixo dela.".replace(".", ",", 1) if enrijecida == tv.NAS_DUAS else ", em cima da viga."))
    if (maior := max((float(x.da_calha.max()) for x in nos if x.da_calha is not None), default=0.0)) > 0.005:
        avisos.append(f"A calha do beiral pesa fora do eixo da terça: a alma ou o enrijecedor dela, os parafusos e as mesas levam também esse momento, de até {formatar_numero(maior, 2)} kN·m.")
        if tv.MESA_DA_TERCA in pior and not pior[tv.MESA_DA_TERCA].ok and any(x.simbolo == "M da calha" for x in pior[tv.MESA_DA_TERCA].passos):
            avisos.append("A mesa da terça não aguenta os parafusos puxados, com o momento da calha na conta. Use um perfil de mesa mais grossa ou prenda o suporte da calha também na parede.")
    avisos += dict.fromkeys((*sem_torcao, *(a for x in nos for a in x.avisos)))
    ids = tuple(dict.fromkeys(e.id for x in (n, *nos) for e in x.tercas))
    return dict(nome=nome, ids=ids, chapa=ligacao, quantos=len(nos), verificacoes=tuple(verificacoes), avisos=tuple(avisos),
                aco="—" if enrijecida == tv.SEM else ACO, detalhe=SobreAViga(d, enrijecida, tuple((x.apoio, tuple(e.id for e in x.tercas)) for x in nos), tipo, s))
