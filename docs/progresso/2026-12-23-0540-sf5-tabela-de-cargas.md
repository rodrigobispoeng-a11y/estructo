## 23/12/2026 — SF.5 e SF.6: tabela geral de cargas atualizada depois do global e sobras da revisão do SF.3

- Item: SF.5 e SF.6 (`docs/roadmap/43-sf.md`).
- **Tabela geral de cargas** (`desenho/tabela_cargas_folha.py`): as reações mudam com qualquer planta, e só a janela
  «Planta de cargas» refazia a tabela. Ao fim do global ela é refeita com o pórtico guardado e comparada com a da folha;
  se mudou, a folha de locação fica desatualizada. Atualizar e emitir trocam o desenho na mesma vista (folha e
  escala do usuário), com o canto superior direito onde estava; as observações descem o que a tabela cresceu. Atualizar e emitir nunca resolvem o pórtico: sem o do
  modelo de agora, a tabela fica e a folha segue marcada.
- **Marcas:** eixo criado ou mudado; terreno ligado em qualquer pavimento; corte do edifício posto noutra folha.
- **Emissão:** o desenho que não deu para refazer sai como estava, com aviso, e a folha segue desatualizada.
- **Defeito achado:** a folha de armação com fôrma mudada esperava o registro do global no edifício, que nenhum
  processamento grava, e nunca ficava em dia. Agora deixa de esperar quando o global detalha todos os elementos dela.
- **Revisão independente:** reprovou a primeira versão (na emissão em processos a tabela com linha a mais sumia do
  arquivo; a marca do corte do edifício se confundia com a espera do global; a tabela saía da folha do usuário; trocar os
  casos pedia outro global; desfazer trazia as cargas antigas «em dia»). Corrigido, com teste para cada um. As vistas da
  folha agora vão junto ao processo da emissão, e as opções da tabela saíram das assinaturas da análise.
- **Medida (edifício-exemplo, `tools/bench/capturar_sf5.py`):** conferir a tabela ao fim do global 0,2 a 0,4 s; atualizar a
  folha de locação 1,1 s. Laje do Reservatório 10 cm mais grossa: Fz máx. da S3 de 184,13 para 187,29 tf.
- Testes: `tests/test_folhas_tabela_cargas_sf5.py` (reações escritas à mão).
- Aprovado pelo Eng. Rodrigo em 23/12/2026. Pendências: SF.7 (registrar o global no edifício).
- Na mescla com a main (23/12): um processo pronto da emissão (EM.26) que caísse logo antes do envio das folhas parava a
  emissão, porque o executor demora a se dar por quebrado; agora confere se os processos estão vivos (teste sob carga: 6
  falhas em 36 antes, 0 em 72 depois).
