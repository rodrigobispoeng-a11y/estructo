## 13/12/2026 — Estabilidade: editor de documento não cai ao editar a chamada pelo painel Propriedades

Thread «Acabar com os fechamentos inesperados do programa» (vigia no notebook). Editar o texto ou a altura de uma
chamada, ou o nível de um objeto, pelo painel Propriedades do editor de documento fechava o programa (violação de
acesso no Qt6Core). O painel se remonta dentro do sinal do próprio campo editado (`editingFinished`,
`currentIndexChanged`), e `PainelPropriedades._limpar` apagava os campos com `QFormLayout.removeRow` ainda dentro
desse sinal. Agora a linha sai com `takeRow` e cada widget é escondido e apagado com `deleteLater`.
Teste novo `tests/test_propriedades_editor_sem_queda.py` (falha na main, passa com a correção). Não muda desenho.
Lição: nunca apagar widget na hora (removeRow, setParent(None), del) dentro de um sinal que pode ter vindo dele;
esconder e deleteLater.
