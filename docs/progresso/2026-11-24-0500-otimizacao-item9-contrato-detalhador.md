## 24/11/2026 05h00 — Revisão de otimização, item 9: contrato único de detalhador e igualar nas vigas

**O que mudou.**

- `aplicacoes/detalhar.py`: cada tipo do «Detalhar elementos» é um `Detalhador` em `DETALHADORES`, com estes campos:
  - tipo e rótulo;
  - detalhes que gera;
  - `documentos(Contexto)`;
  - `chaves_de_igualacao(Contexto)`, quando há igualação;
  - os tipos de aplicação cujo editor mostra o botão.

  O `Contexto` leva o projeto, o edifício e os processamentos (pilares, sapatas, blocos, grelhas, muros). `gerar`
  percorre o registro. `TIPOS`, `ROTULOS` e `DETALHES_DO_TIPO` passam a ser vistas dele, e a interface pública não
  muda.
- `detalhar.assinatura_documento(doc, nome, outros_nomes)` é a assinatura genérica de um detalhe. Ela tira os ids
  (e os `*_id` da aplicação), ignora a ordem dos objetos, arredonda os números a 1e-6 e troca o nome do elemento e os
  rótulos dos apoios por marcas. Dois elementos com a mesma assinatura têm o mesmo detalhe.
- `aplicacoes/igualar.py`: as chaves e o `TIPO_DO_DETALHE` vêm do registro, e o `if` por tipo saiu.
- **Vigas ganham «Igualar elementos similares»**, como blocos, sapatas e pilares:
  - campo `Viga.igualado`;
  - `vigas_do_modelo.chaves_de_igualacao`;
  - `documentos` agrupa as igualadas: a primeira sai como «V1=V2» com multiplicador e a outra com a tarja;
  - a viga que mudou sai no detalhe próprio, com aviso.

  O botão aparece no editor da viga, porque o `TIPO_DO_DETALHE` agora tem «viga». Na janela principal, a única
  mudança é `procs.get(tipo)`.
- Lajes e punção saem em planta por pavimento, e muros e escadas por trecho, então ficam sem igualação.

**Testes.** Novo `tests/test_detalhador_contrato.py`. Oráculo: três vigas biapoiadas de 5 m; V1 e V2 são a mesma
viga (20 × 50, 10 kN/m) e V3 tem 60 cm de altura. V1 e V2 são igualadas e V3 não; se V2 muda, sai sozinha com
aviso. Desfazer limpa a igualação. A assinatura troca só a palavra inteira.

**Pendências.** O botão nas vigas, sem processamento guardado na janela, resolve a grelha de cada planta de novo.
Isso é lento no edifício grande, mas fica certo. Usar a grelha do global quando a janela passar a guardá-la.
