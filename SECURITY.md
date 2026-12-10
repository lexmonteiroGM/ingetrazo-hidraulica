# Segurança e privacidade

Esta extensão roda **dentro** do IngeTrazo, na sua máquina.

- não faz chamadas de rede;
- não envia dados para servidor nenhum;
- **não executa** outros programas;
- **não escreve nada ao ser carregada** — só na pasta de extensões, para
  ser lida;
- grava arquivos **apenas quando você clica** em «Salvar lista de materiais»
  ou «Gerar PDF», e só na **pasta do documento `.igz`** (ou em Documentos,
  se o documento nunca foi salvo).

Os arquivos gravados são sempre os mesmos quatro:
`orcamento_hidraulico.json`, `orcamento_hidraulico.csv`,
`lista_materiais.pdf` e `ListaMateriais.html`.

> **Desenvolvimento:** existe um modo que copia o próprio código para
> `restauracao_versao_<versao>/` a cada início. Ele só roda com a variável de
> ambiente `HIDRAULICA_DEV=1` e **nunca** na instalação normal.

A página `ListaMateriais.html` roda no navegador, também sem rede:
os arquivos são carregados por você. Os preços editados ficam no
`localStorage` do navegador.

Se você encontrar um problema de segurança, abra uma issue descrevendo o
caso — ou, se envolver dados de projeto, entre em contato em particular.
