"""Variantes de um edifício (pedido do Eng. Rodrigo, 21/11/2026): a cópia para teste fica ligada ao principal, não
emite, compara com ele e pode virar principal. Só domínio."""
from __future__ import annotations

from estructo.desenho.emitir import emitir
from estructo.modelo import Criterio, validar
from estructo.modelo import variantes as va
from tools.exemplo_3d import projeto_exemplo


def _projeto():
    projeto = projeto_exemplo(recursos_recentes=False)
    return projeto, projeto.edificios[0]


def test_variante_ligada_ao_principal_com_nome_e_sem_lista_de_emissao():
    projeto, ed = _projeto()
    v1 = va.criar_variante(projeto, ed, "teste sem P12", "21/11/2026", "Eng. Rodrigo")
    assert v1.variante_de == ed.id and v1.nome == f"{ed.nome}-V1"
    assert v1.variante == {"descricao": "teste sem P12", "data": "21/11/2026", "autor": "Eng. Rodrigo"}
    assert v1.folhas == [] and v1.documentos == []
    v2 = va.criar_variante(projeto, v1, "outra")          # variante de variante liga ao mesmo principal
    assert v2.variante_de == ed.id and v2.nome == f"{ed.nome}-V2"
    assert va.variantes_de(projeto, ed) == [v1, v2] and va.principal_de(projeto, v2) is ed
    assert not [p for p in validar(projeto) if p.caminho.endswith("variante_de")]
    v2.variante_de = "inexistente"
    assert any("não existe mais" in p.mensagem for p in validar(projeto))


def test_variante_nao_emite(tmp_path):
    projeto, ed = _projeto()
    v1 = va.criar_variante(projeto, ed)
    r = emitir(projeto, v1, [], tmp_path, "21/11/2026")
    assert any(va.AVISO_EMISSAO in a for a in r.avisos) and not list(tmp_path.iterdir())


def test_comparar_lista_o_que_mudou():
    projeto, ed = _projeto()
    v1 = va.criar_variante(projeto, ed)
    assert va.comparar(projeto, ed, v1) == []                   # cópia fiel: nada mudou (ids novos não contam)
    pav = next(p for p in v1.pavimentos if p.vigas)
    viga = pav.vigas[0]
    viga.b = viga.b + 0.05
    removido = v1.pilares.pop()
    v1.fck = 40.0
    proprio = next((c for c in projeto.criterios if c.chave == "gama_c" and c.alvo == v1.id), None)
    if proprio is None:
        projeto.criterios.append(Criterio("gama_c", 1.5, "edifício", v1.id))
    else:
        proprio.valor = 1.5
    dif = va.comparar(projeto, ed, v1)
    assert "Edifício: mudou o fck" in dif
    assert f"Pilar {removido.nome}: removido na variante" in dif
    assert f"{pav.nome} › Viga {viga.nome}: mudou a largura b" in dif
    assert any(d.startswith("Critério gama_c") and d.endswith("→ 1.5") for d in dif)


def test_tornar_principal_troca_os_papeis_e_leva_a_lista_de_emissao():
    projeto, ed = _projeto()
    folhas = list(ed.folhas)
    v1 = va.criar_variante(projeto, ed, "teste", "21/11/2026")
    v2 = va.criar_variante(projeto, ed, "outro")
    posicao = projeto.edificios.index(ed)
    va.tornar_principal(projeto, v1)
    assert v1.variante_de == "" and v1.variante == {} and projeto.edificios[posicao] is v1
    assert ed.variante_de == v1.id and v2.variante_de == v1.id
    assert ed.variante["descricao"] == "Principal anterior"
    assert v1.folhas == folhas and ed.folhas == []
    assert not [p for p in validar(projeto) if p.caminho.endswith("variante_de")]


def test_copia_com_muro_nao_repete_id():
    """Achado ao gerar o edifício-modelo (21/11/2026): Duplicar copiava o muro com o mesmo id («ID repetido»)."""
    from estructo.modelo import ERRO
    projeto = projeto_exemplo()
    ed = projeto.edificios[0]
    assert any(p.muros for p in ed.pavimentos)
    va.criar_variante(projeto, ed)
    assert not [p.mensagem for p in validar(projeto) if p.severidade == ERRO]
