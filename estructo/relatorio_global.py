"""Relatório de ocorrências do processamento global (pedido do Eng. Rodrigo, 22/11/2026, 20h23 Cuiabá). Sem Qt.

«Ao finalizar o processamento global, deve ser aberta uma janela com a lista de erros: elementos sem dimensionamento,
elementos com erro, etc.» Aqui se junta, a partir do `execucao_global.ResultadoGlobal`, tudo o que não fechou, numa
lista só, por elemento, sem cálculo próprio (só lê o que cada processamento já validado devolveu):

- ERRO: passo que não rodou (pórtico que não monta, grelha que não resolve), planta ou esforço que ficou fora do pórtico
  (pilares e fundações com carga a menos), elemento com erro de cálculo (viga não
  dimensionada, lance de pilar sem arranjo, sapata ou bloco com erro, muro com erro) e elemento que não atende;
- SEM DIMENSIONAMENTO: elemento que sai do detalhamento com a armação de partida ou sem detalhe;
- AVISO: os demais avisos do detalhamento (armadura mínima adotada, hipóteses), para conferência.

A janela (`estructo_ui/janelas/relatorio_global.py`) mostra a lista com filtro por gravidade; a Central de avisos
continua com os códigos de cada frente.
"""
from __future__ import annotations

from dataclasses import dataclass

ERRO, SEM_DIMENSIONAMENTO, AVISO = "Erro", "Sem dimensionamento", "Aviso"
ORDEM_GRAVIDADE = (ERRO, SEM_DIMENSIONAMENTO, AVISO)
# avisos do detalhamento que dizem que o elemento ficou sem o cálculo (as aplicações escrevem assim)
_SEM_CALCULO = ("sem o dimensionamento", "sem a armadura dimensionada", "armação de partida", "não detalhad",
                "não dimensionad", "não verificada", "grelha não resolvida", "não atende")


# avisos do pórtico que tiram carga ou esforço de pilares, vigas e fundações (auditoria de 24/12/2026): o dimensionamento
# sai «atende» com menos carga que a real, então são erro, não mensagem de andamento
_FORA = "lajes fora do pórtico"
_CARGA_A_MENOS = (_FORA, "sem a transferência das grelhas", "sem o hiperestático de protensão",
                  "sem o pórtico enrijecido", "sem a envoltória do VTN", "sem a etapa de montagem")


@dataclass(frozen=True)
class Ocorrencia:
    gravidade: str        # ERRO, SEM_DIMENSIONAMENTO, AVISO
    etapa: str            # «Vigas», «Pilares», ...
    local: str            # pavimento ou «Edifício»
    elemento: str         # nome do elemento (vazio quando é o passo inteiro)
    mensagem: str


def ocorrencias(edificio, r) -> list[Ocorrencia]:
    """A lista ordenada por gravidade, etapa, local e elemento."""
    from estructo import execucao_global as eg
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    saida: list[Ocorrencia] = []

    def add(g, etapa, local, elemento, msg):
        saida.append(Ocorrencia(g, etapa, local or "Edifício", elemento, str(msg).strip()))

    if r.cancelado:
        add(ERRO, "Processamento", "", "", "cancelado pelo usuário: os passos que não terminaram ficaram sem resultado")
    for passo, erro in r.erros.items():
        add(ERRO, eg.TITULOS.get(passo, "Processamento"), "", "", erro)
    for local, texto in _cargas_a_menos(r, nomes.values()):
        add(ERRO, "Pórtico", local, "", texto)
    for pav_id, erro in r.erros_vigas.items():
        add(ERRO, "Vigas", nomes.get(pav_id, pav_id), "", f"grelha não resolvida ({erro}); vigas, lajes e punção da "
            "planta sem dimensionamento")
    for pav_id, proc in r.vigas.items():
        for vp in proc.vigas.values():
            if not vp.ok:
                add(ERRO, "Vigas", nomes.get(pav_id, pav_id), vp.nome, f"não dimensionada ({vp.erro})")
            elif getattr(vp, "erro_calculo", None):            # D-1013: detalhe com a armadura do TQS, sem cálculo
                add(ERRO, "Vigas", nomes.get(pav_id, pav_id), vp.nome,
                    f"não dimensionada ({vp.erro_calculo}); detalhe com a armadura do TQS (D-1013)")
    if r.pilares is not None:
        for p in r.pilares.pilares.values():
            for la in p.lances:
                if la.erro:
                    add(ERRO, "Pilares", la.nivel, p.nome, f"lance sem dimensionamento ({la.erro})")
                elif not la.ok:
                    add(ERRO, "Pilares", la.nivel, p.nome, "o dimensionamento do lance não atende (ver Central)")
    if r.sapatas is not None:
        for s in r.sapatas.sapatas.values():
            if s.erro:
                add(ERRO, "Sapatas", nomes.get(s.pavimento_id, ""), s.nome, s.erro)
            elif not s.ok:
                falhas = [t for t, v in (("tensão no solo", s.resultado.solo_atende), ("flexão",
                          s.resultado.flexao_atende), ("cortante", s.resultado.cortante_atende),
                          ("punção", s.resultado.puncao_atende)) if v is False]
                add(ERRO, "Sapatas", nomes.get(s.pavimento_id, ""), s.nome, "não atende: " + ", ".join(falhas))
        for va in getattr(r.sapatas, "alavancas", {}).values():
            if not va.ok:
                add(ERRO, "Sapatas", "", va.nome, f"viga alavanca sem dimensionamento ({va.erro})")
            for falha in getattr(va, "avisos", None) or ():       # ID.2: serviço, o detalhe sai armado (D-1290)
                add(AVISO, "Sapatas", "", va.nome, f"viga alavanca não atende em serviço: {falha}")
    if getattr(r, "radiers", None) is not None:
        from estructo.fundacoes import radier_resultados as rr
        for nome, pav_id, erro in r.radiers.erros.values():
            add(ERRO, "Radier", nomes.get(pav_id, ""), nome, erro)
        for z in r.radiers.radiers.values():
            falhas = [rr.minuscula(v.nome) for v in rr.verificacoes(z) if v.atende is False]
            if falhas:
                add(ERRO, "Radier", nomes.get(z.pavimento_id, ""), z.nome, "não atende: " + ", ".join(falhas))
            elif not z.ok:
                add(SEM_DIMENSIONAMENTO, "Radier", nomes.get(z.pavimento_id, ""), z.nome, "há verificação sem dado para concluir")
    if r.blocos is not None:
        for b in r.blocos.blocos.values():
            if not b.ok:
                motivo = b.erro
                if not motivo:
                    try:      # os ERROS da Central do bloco (estaca acima da admissível, treliça, nós, ancoragem)
                        from estructo import avisos as av
                        motivo = "; ".join(f"{a.codigo} {a.mensagem}" for a in b.avisos_central()
                                           if a.gravidade in (av.ERRO, av.ERRO_GRAVE))
                    except Exception:                 # noqa: BLE001 (o motivo é só texto; o erro já está listado)
                        motivo = ""
                add(ERRO, "Blocos", nomes.get(getattr(b, "pavimento_id", ""), ""), b.nome,
                    motivo or "o bloco não atende (ver Central)")
    if getattr(r, "metalicas", None) is not None:             # MET.21
        from estructo.aco import relatorio as ra
        nomes_aco = {x.id: x.nome for x in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas),
                                            *edificio.barras_metalicas, *edificio.chapas_metalicas)}
        for a in ra.avisos_dos_perfis(None, edificio, r.metalicas):
            add({ra.NAO_ATENDE: ERRO, ra.SOLDA_NAO_ATENDE: ERRO, ra.FIXADOR: ERRO, ra.TELHA: ERRO, ra.NAO_VERIFICADO: SEM_DIMENSIONAMENTO, ra.SOLDA_SEM_CONTA: SEM_DIMENSIONAMENTO,
                 ra.ALMA_NAO_ATENDE: ERRO, ra.ALMA_SEM_CONTA: SEM_DIMENSIONAMENTO}.get(a.codigo, AVISO),
                "Soldas" if a.codigo in (ra.SOLDA_NAO_ATENDE, ra.SOLDA_SEM_CONTA) else "Perfis de aço", "",
                nomes_aco.get(a.elemento_id, ""), a.mensagem)
    muros = {m.id: (m.nome, p.nome) for p in edificio.pavimentos for m in getattr(p, "muros", None) or []}
    for muro_id, res in r.muros.items():
        if res.erro:
            nome, local = muros.get(muro_id, (muro_id, ""))
            add(ERRO, "Muros", local, nome, res.erro)
    for a in r.avisos_detalhes or []:
        etapa, _, resto = a.partition(": ")
        etapa = etapa.split(" (")[0] if resto else "Detalhamento"
        resto = resto or a
        g = SEM_DIMENSIONAMENTO if any(t in resto for t in _SEM_CALCULO) else AVISO
        local, elemento = _local_e_elemento(resto, nomes.values())
        if elemento and g == SEM_DIMENSIONAMENTO and any(o.gravidade == ERRO and o.elemento == elemento
                                                          for o in saida):
            continue                          # o mesmo elemento já está nos erros, com o motivo
        if elemento:                          # «Tipo L3: não detalhada» → «não detalhada» (local e elemento à parte)
            cabeca = f"{local} {elemento}:" if local else f"{elemento}:"
            if resto.startswith(cabeca):
                resto = resto[len(cabeca):].strip()
        add(g, etapa, local, elemento, resto)
    chave = {g: k for k, g in enumerate(ORDEM_GRAVIDADE)}
    return sorted(saida, key=lambda o: (chave[o.gravidade], o.etapa, o.local, o.elemento))


def _cargas_a_menos(r, pavimentos) -> list[tuple[str, str]]:
    """[(planta ou «», mensagem)] do que ficou fora do pórtico; a planta repetida (várias ocorrências) sai uma vez."""
    avisos = list(r.avisos_portico or [])
    for proc in (r.pilares, r.sapatas, r.blocos):         # os avisos do pórtico vão também em cada um deles
        avisos += [str(a) for a in getattr(proc, "avisos", None) or ()]
    saida: dict = {}
    for a in avisos:
        if not any(t in a for t in _CARGA_A_MENOS):
            continue
        planta = next((n for n in sorted(pavimentos, key=len, reverse=True) if f"planta {n}, {_FORA}" in a), "")
        texto = a if not planta else (f"a grelha não resolve ({a.partition('não resolve (')[2].partition('); ')[0]}): pilares, "
                                      "vigas e fundações dimensionados sem a carga das lajes desta planta")
        saida.setdefault((planta, texto if planta else texto.partition(" (")[0]), texto)
    return [(planta, texto) for (planta, _chave), texto in saida.items()]


def _local_e_elemento(texto: str, pavimentos) -> tuple[str, str]:
    """«Tipo L3: não detalhada» → («Tipo», «L3»); «VA1: ...» → («», «VA1»)."""
    cabeca = texto.split(":")[0]
    for nome in sorted(pavimentos, key=len, reverse=True):
        if cabeca.startswith(nome + " "):
            return nome, cabeca[len(nome) + 1:].strip()
    return "", cabeca.strip() if len(cabeca) <= 24 else ""


def contagem(lista) -> dict[str, int]:
    return {g: sum(1 for o in lista if o.gravidade == g) for g in ORDEM_GRAVIDADE}
