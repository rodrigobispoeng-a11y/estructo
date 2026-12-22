## 19/12/2026: OK dos Dados do edifício travado por pendência antiga (edifício importado do TQS)

Defeito relatado pelo Eng. Rodrigo: num edifício importado do TQS, mudar só o cliente ou o endereço da obra nos Dados do
edifício deixava o OK cinza, e a obra não podia ser salva com esses dados.

**Causa:** `JanelaEdificio._atualizar` travava o OK com qualquer erro de `validar` no edifício, mesmo um erro que o
modelo já tinha ao abrir a janela (elemento importado com pendência). Assim, nenhuma mudança passava, nem uma que mexe só
na obra.

**O que mudou:** a janela guarda as pendências da 1ª atualização, quando a tela ainda está intacta. Só uma pendência
NOVA trava o OK. As antigas aparecem à parte («Pendências que o edifício já tinha (não impedem o OK; corrija no
modelo)»).

**Testes:** `tests/test_ok_dados_edificio_pendencia_antiga.py`: pilar com seção zero antes de abrir. Endereço e cliente
habilitam o OK; nome em branco (pendência nova) ainda trava. Sem a correção, os dois testes falham.

**Pendências:** nenhuma.
