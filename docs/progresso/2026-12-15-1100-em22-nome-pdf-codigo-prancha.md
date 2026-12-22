## 15/12/2026 — EM.22: PDF da folha com o código da prancha no nome

Pedido do Eng. Rodrigo (15/12/2026): «ao emitir uma folha em PDF ela deve automaticamente receber o código da prancha».

A emissão pela lista já gravava `<código>.pdf` (`emitir.nome_do_arquivo`, D-1300: na nomenclatura do escritório o
nome é o próprio código, que já termina na revisão). Faltava o «Exportar PDF» (e DXF) da folha aberta, que sugeria o
título da folha. Agora a janela de salvar sugere o mesmo nome da emissão (`AbaFolha.nome_sugerido`), ex.
`001-SCO-LO-ARM-FUN-LOC-R00.pdf`; sem código montável, fica o título.

Desenho e tempos de emissão não mudam (só o nome sugerido na janela). Teste com oráculo à mão:
`tests/test_nome_pdf_codigo_prancha_15_12.py`.

Pendência: o Eng. Rodrigo pediu o PR em aberto para acrescentar observações.
