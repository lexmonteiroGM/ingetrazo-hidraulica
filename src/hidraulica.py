# SPDX-License-Identifier: GPL-3.0-or-later
"""Hidráulica — eixos de tubulação para IngeTrazo (v0.3).

O QUE ESTA VERSÃO FAZ
---------------------
Um comando que traça o EIXO de um ramal click a click (com snap e o campo
de medida), e um painel lateral onde você escolhe o sistema e o diâmetro e
manda gerar o tubo. O eixo fica gravado NO DOCUMENTO, dentro do próprio
grupo do tubo, em ``group.ext["hidraulica"]`` — então sobrevive a salvar,
abrir, copiar e mover, e a geometria pode ser refeita a qualquer momento.

Isto é a fatia mínima de propósito: prova a arquitetura (eixo → geometria →
dados → orçamento) antes de investirmos em peças, junções e normas.

A v0.2 traz o DN POR TRECHO (``versao`` 4) — a base da peça adaptativa. A
v0.3 traz o CATÁLOGO (dado, com bitola real e preço com origem), o GERADOR
procedural (``gerar_peca``) e a MATERIALIZAÇÃO (um grupo por peça, uma etapa
de desfazer). Documentos v2/v3 continuam legíveis sem migração.

O QUE AINDA NÃO FAZ (próximas fatias)
-------------------------------------
exportar o catálogo em ``.iglib``, sobreposições, elementos terminais
(registro, torneira), ventilação da NBR 5626 e o exportador de orçamento.

INSTALAÇÃO
----------
Copie este arquivo para ``%APPDATA%\\ingetrazo\\plugins\\`` (menu
Extensions ▸ Open plugins folder) e reinicie o IngeTrazo. Aparece
Extensions ▸ Desenhar eixo de tubulação, e a aba «Hidráulica» na bandeja.

TESTE
-----
``python tests/test_puro.py`` — roda o miolo (grafo, ângulos, DN por
trecho, proposta de juntas) sobre os dados reais do ``Aguateste.igz``,
sem abrir o IngeTrazo.
"""
from __future__ import annotations

import logging
import math
import os
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QVector3D
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from tools.base import Tool, ToolContext

log = logging.getLogger("ingetrazo.plugins.hidraulica")

#: A chave com que esta extensão grava os seus dados (app.key e group.ext).
KEY = "hidraulica"

#: Versão da extensão. Aparece no painel: se o número não bater com o do
#: arquivo instalado, o IngeTrazo ainda está com a versão antiga carregada
#: (extensão só é lida no startup).
VERSAO = "3.11"

# ---------------------------------------------------------------------------
# IDIOMA
# ---------------------------------------------------------------------------
#
# A extensão nasceu em português. Aqui entra a tradução da INTERFACE (o que
# o usuário lê), separada da NORMA (o que ele instala): idioma e perfil
# normativo são coisas diferentes — um espanhol pode usar NBR, um brasileiro
# pode projetar nos EUA. Amarrar os dois seria acertar por acidente.
#
# O esquema é o mesmo do catálogo do IngeTrazo: um dicionário por idioma e
# uma chave estável (`tr("chave")`). Chave que não existe cai no inglês e,
# se nem lá existir, devolve a própria chave — nunca levanta exceção, para
# uma tradução faltando não quebrar o painel.
IDIOMAS = ("pt", "es", "en")
IDIOMA_PADRAO = "pt"

#: Idioma ativo. `setup(app)` troca pelo idioma do IngeTrazo quando dá.
_idioma = IDIOMA_PADRAO

TEXTOS = {
    "pt": {
        "titulo": "Tubulação hidráulica · v{versao}",
        "s1": "1 · Criar tubulação",
        "s2": "2 · Conexões e juntas",
        "s3": "3 · Inserir peça no eixo",
        "s4": "4 · Listas e orçamento",
        "sr": "Resumo de tubos e peças",
        "sistema_dn": "Sistema e DN do novo ramal",
        "dn_mm": "Diâmetro nominal (mm)",
        "bt_linhas": "Tubular linhas selecionadas",
        "bt_seguir": "Seguir linha existente",
        "bt_aplicar": "Aplicar sistema/DN ao(s) ramal(ns) selecionado(s)",
        "bt_materializar": "Materializar juntas",
        "bt_regenerar": "Regenerar peças",
        "bt_alternativas": "Alternativas da peça",
        "bt_lista": "Salvar lista de materiais (JSON/CSV)",
        "bt_pdf": "Gerar PDF da lista de materiais",
        "bt_registro": "Inserir registro no eixo",
        "bt_transp": "Inserir curva de transposição",
        "bt_caixa": "Inserir caixa (clique no ponto)",
        "bifurcacao": "Bifurcação deste ramal:",
        "bif_y": "Junção Y",
        "bif_te": "Tê",
        "registro": "Registro",
        "lado_manopla": "Lado da manopla",
        "acabamento": "Acabamento",
        "com_acab": "Com acabamento",
        "sem_acab": "Sem acabamento",
        "fixacao": "Fixação (esfera)",
        "roscavel": "Rosqueável",
        "soldavel": "Soldável",
        "caixa": "Caixa",
        "lado_transp": "Lado da curva de transposição",
        "tubos_doc": "Tubos no documento",
        "pecas_titulo": "Peças (pelos ângulos do eixo)",
        "juntas_titulo": "Juntas detectadas",
        "sem_ramal": "Nenhum ramal ainda. Use «Tubular linhas selecionadas».",
        "total_eixo": "Total de eixo: {v} m",
        "guia": (
            "COMO PROCEDER\n"
            "1. Desenhe as LINHAS de eixo do ramal (ferramenta Linha) — elas "
            "são o caminho da tubulação. Uma linha contínua = um ramal.\n"
            "2. Selecione as linhas na viewport (ou no navegador) e clique em "
            "«Tubular linhas selecionadas». Cada caminho vira um grupo "
            "«Sistema · Ramal N», com camada e IFC próprios.\n"
            "3. As conexões são DETECTADAS pelos ângulos do eixo e criadas "
            "dentro do grupo do ramal com «Materializar juntas».\n"
            "4. Para a lista de materiais, use «Salvar lista» (JSON/CSV) ou "
            "«Gerar PDF» — os arquivos vão para a pasta do .igz.\n"
            "5. CAIXAS: desenhe um CÍRCULO no local da caixa e clique em "
            "«Inserir caixa» — o diâmetro do círculo vira a bitola."),
        # ---- mensagens de status / dica ----
        "m_pecas_criadas": "{n} peça(s) criada(s).",
        "m_pecas_refeitas": "{n} peça(s) refeita(s).",
        "m_sem_juntas_novas": (
            "Nenhuma junta nova — as existentes já estão materializadas. "
            "Para refazer todas, use «Regenerar peças»."),
        "m_sel_sem_juntas": (
            "A seleção não tem juntas novas (há {n} no documento). "
            "Selecione o grupo do ramal ou nada (para todas)."),
        "m_sem_catalogo": (
            "{criadas} peça(s) criada(s). {faltando} junta(s) sem peça no "
            "catálogo: {tipos} DN{dns}. Acrescente a peça em CATALOGO e use "
            "«Regenerar peças»."),
        "m_ramais": "{n} ramal(is) — {total} m: {nomes}",
        "m_ramal_criado": "Criado «{nome}» — {comp} m de eixo.",
        "m_selecione_linhas": (
            "Selecione as LINHAS de apoio (linhas soltas, sem face). "
            "Bordas de face não servem como eixo."),
        "m_sem_ramal": "As linhas selecionadas não formam nenhum ramal.",
        "m_nenhum_tubo": "Nenhum tubo criado: as linhas não formam caminho.",
        "m_sel_nao_ramal": "Seleção não é um ramal desta extensão: {nomes}",
        "m_selecione_ramal": (
            "Selecione um ou mais grupos de ramal no navegador para alterar "
            "sistema e DN."),
        "m_escolha_sis_dn": "Escolha sistema e DN antes de aplicar.",
        "m_aplicado": "Aplicado sistema {sis} DN{dn} a {n} ramal(is).",
        "m_erro_aplicar": "Não consegui aplicar: {erro}",
        "m_erro_ferramenta": "Não consegui ativar a ferramenta: {erro}",
        "m_mire_linha": (
            "Mire uma LINHA já desenhada e clique num ponto de snap. O eixo "
            "segue o caminho da linha. Enter cria o ramal; Esc cancela."),
        "m_clique_pontos": (
            "Clique os pontos do eixo. Enter ou duplo clique cria o ramal; "
            "Esc cancela."),
        "m_sel_para_bif": "Selecione um ramal para definir a peça da bifurcação.",
        "m_bif_gravada": "{nome}: bifurcação em {peca}.",
        "m_linhas_tubuladas": (
            "{n} tubo(s) criado(s) sobre as linhas selecionadas. As linhas de "
            "origem continuam no modelo — apague-as ou mude de camada."),
        "m_linhas_instrucao": (
            "Selecione as linhas que serão os eixos e clique de novo (só "
            "valem linhas soltas, não bordas de faces)."),
        "m_erro_tubular": "Não consegui tubular as linhas: {erro}",
        "m_erro_propor": "Não consegui propor as juntas: {erro}",
        "m_erro_regenerar": "Não consegui regenerar as peças: {erro}",
        "m_erro_derivar": "(erro ao derivar: {erro})",
        "m_erro_salvar": "Não consegui salvar a lista: {erro}",
        "m_erro_pdf": "Não consegui gerar o PDF: {erro}",
        "m_lista_salva": "Lista salva em {caminho}",
        "m_pdf_salvo": "PDF salvo em {caminho}",
        "m_pdf": "PDF: {caminho}",
        "m_registro_inserido": "Registro {tipo} DN{dn} inserido.",
        "m_peca_trocada": "Peça trocada por {nome}.",
        "m_clique_eixo": "Clique mais perto do eixo de um ramal (até 15 cm).",
        "m_registro_lado": (
            "Clique no eixo. «Lado da manopla» gira a manopla em 90°."),
        "m_transp_clique": (
            "Clique no eixo de um ramal para inserir a curva de transposição."),
        "m_transp_curto": "Trecho curto demais para a curva de transposição.",
        "m_transp_ok": "{nome} inserida.",
        "m_caixa_clique": (
            "Clique no ponto da caixa. Se houver um CÍRCULO ali, a bitola sai "
            "do diâmetro dele."),
        "m_caixa_sem_bitola": (
            "Bitola não escolhida para «{tipo}». Bitolas: {opcoes}. Selecione "
            "no painel."),
        "m_caixa_ok": "{nome} inserida.",
        "m_caixa_falhou": (
            "Não consegui inserir «{tipo} {bitola}»: essa bitola não está no "
            "catálogo desse tipo."),
        "m_selec_peca": (
            "Selecione uma conexão (uma peça do ramal) e clique de novo."),
        "m_qual_peca": "Qual peça?",
        "m_peca_do_ramal": "Peça deste ramal:",
        "m_sem_alternativa": (
            "Nenhuma alternativa no catálogo para {nome} DN{dn}."),
        "m_nenhum_ramal": "Nenhum ramal: os ramais estão retos.",
        "m_pecas_retas": "Nenhuma peça: os ramais estão retos ou sem ângulo.",
        "m_encontros": "{n} encontro(s) entre ramais -> tê.",
        "m_sem_ramal2": "Nenhum ramal ainda. Crie as linhas e tubule.",
        "m_lista_completa": "Lista salva em {pasta}. Inclui o ListaMateriais.html (abra e carregue o JSON).",
        "m_lista_sem_html": "Lista salva em {pasta}. O ListaMateriais.html NAO foi encontrado: copie ele para a pasta (senao o pacote sai sem a pagina de orcamento).",
        "idioma": "Idioma",
        "idioma_dica": "Idioma da interface. Segue o IngeTrazo; trocar aqui vale na hora.",
        "pdf_titulo": "Lista de materiais hidráulicos",
        "pdf_obra": "Obra",
        "pdf_gerado": "Gerado em",
        "pdf_codigo": "Código",
        "pdf_descricao": "Descrição",
        "pdf_sist": "Sist.",
        "pdf_qtd": "Qtd",
        "pdf_un": "Un",
        "pdf_barras": "Barras 6m",
        "pdf_preco": "Preço un.",
        "pdf_totalcol": "Total",
        "pdf_total": "TOTAL DE MATERIAIS",
        "pdf_sem_preco": "SEM PREÇO",
        "pdf_resumo": "Resumo financeiro",
        "pdf_por_ramal": "Por ramal",
        "pdf_ramal": "Ramal",
        "pdf_pecas": "Peças",
        "cat_tubo": "Tubos",
        "cat_peca": "Conexões",
        "cat_registro": "Registros",
        "cat_luva": "Luvas",
        "cat_transposicao": "Curvas de transposição",
        "cat_caixa": "Caixas",
        "m_sem_linha_cursor": "Nenhuma linha sob o cursor — usando o ponto livre. Para seguir uma linha, mire nela.",
        "m_eixo_inicio": "Eixo {sis} DN{dn} ({modo}) — clique o 1º ponto.",
        "m_ponto1": "Clique o 1º ponto do eixo.",
        "m_ponto2": "Clique o 2º ponto. Enter cria o tubo.",
        "m_pontos": "{n} pontos · {comp} m · Enter ou duplo clique cria o ramal.",
        "m_deslocamento": "Deslocamento {x}; {y}; {z}",
        "m_comprimento": "Comprimento {v} m",
        "m_nenhuma_peca": "Nenhuma peça criada: verifique o catálogo e a bitola.",
    },
    "es": {
        "titulo": "Tubería hidráulica · v{versao}",
        "s1": "1 · Crear tubería",
        "s2": "2 · Conexiones y uniones",
        "s3": "3 · Insertar pieza en el eje",
        "s4": "4 · Listas y presupuesto",
        "sr": "Resumen de tubos y piezas",
        "sistema_dn": "Sistema y DN del nuevo ramal",
        "dn_mm": "Diámetro nominal (mm)",
        "bt_linhas": "Tubular líneas seleccionadas",
        "bt_seguir": "Seguir línea existente",
        "bt_aplicar": "Aplicar sistema/DN al/los ramal(es) seleccionado(s)",
        "bt_materializar": "Crear uniones",
        "bt_regenerar": "Regenerar piezas",
        "bt_alternativas": "Alternativas de la pieza",
        "bt_lista": "Guardar lista de materiales (JSON/CSV)",
        "bt_pdf": "Generar PDF de la lista de materiales",
        "bt_registro": "Insertar válvula en el eje",
        "bt_transp": "Insertar curva de trasposición",
        "bt_caixa": "Insertar caja (clic en el punto)",
        "bifurcacao": "Bifurcación de este ramal:",
        "bif_y": "Unión Y",
        "bif_te": "Tee",
        "registro": "Válvula",
        "lado_manopla": "Lado del volante",
        "acabamento": "Acabado",
        "com_acab": "Con acabado",
        "sem_acab": "Sin acabado",
        "fixacao": "Fijación (esfera)",
        "roscavel": "Roscable",
        "soldavel": "Soldable",
        "caixa": "Caja",
        "lado_transp": "Lado de la curva de trasposición",
        "tubos_doc": "Tubos en el documento",
        "pecas_titulo": "Piezas (por los ángulos del eje)",
        "juntas_titulo": "Uniones detectadas",
        "sem_ramal": "Ningún ramal todavía. Use «Tubular líneas seleccionadas».",
        "total_eixo": "Longitud total: {v} m",
        "guia": (
            "CÓMO PROCEDER\n"
            "1. Dibuje las LÍNEAS de eje del ramal (herramienta Línea) — son "
            "el recorrido de la tubería. Una línea continua = un ramal.\n"
            "2. Seleccione las líneas y pulse «Tubular líneas seleccionadas». "
            "Cada recorrido se vuelve un grupo «Sistema · Ramal N».\n"
            "3. Las conexiones se DETECTAN por los ángulos del eje y se crean "
            "dentro del grupo del ramal con «Crear uniones».\n"
            "4. Para la lista de materiales use «Guardar lista» o «Generar "
            "PDF» — los archivos van a la carpeta del .igz.\n"
            "5. CAJAS: dibuje un CÍRCULO en el lugar de la caja y pulse "
            "«Insertar caja» — el diámetro del círculo da la medida."),
        "m_pecas_criadas": "{n} pieza(s) creada(s).",
        "m_pecas_refeitas": "{n} pieza(s) rehecha(s).",
        "m_sem_juntas_novas": (
            "Ninguna unión nueva — las existentes ya están creadas. Para "
            "rehacerlas todas use «Regenerar piezas»."),
        "m_sel_sem_juntas": (
            "La selección no tiene uniones nuevas (hay {n} en el documento). "
            "Seleccione el grupo del ramal o nada (para todas)."),
        "m_sem_catalogo": (
            "{criadas} pieza(s) creada(s). {faltando} unión(es) sin pieza en "
            "el catálogo: {tipos} DN{dns}."),
        "m_ramais": "{n} ramal(es) — {total} m: {nomes}",
        "m_ramal_criado": "Creado «{nome}» — {comp} m de eje.",
        "m_selecione_linhas": (
            "Seleccione las LÍNEAS de apoyo (líneas sueltas, sin cara). Las "
            "aristas de cara no sirven como eje."),
        "m_sem_ramal": "Las líneas seleccionadas no forman ningún ramal.",
        "m_nenhum_tubo": "Ningún tubo creado: las líneas no forman recorrido.",
        "m_sel_nao_ramal": "La selección no es un ramal de esta extensión: {nomes}",
        "m_selecione_ramal": (
            "Seleccione uno o más grupos de ramal para cambiar sistema y DN."),
        "m_escolha_sis_dn": "Elija sistema y DN antes de aplicar.",
        "m_aplicado": "Sistema {sis} DN{dn} aplicado a {n} ramal(es).",
        "m_erro_aplicar": "No pude aplicar: {erro}",
        "m_erro_ferramenta": "No pude activar la herramienta: {erro}",
        "m_mire_linha": (
            "Apunte a una LÍNEA ya dibujada y haga clic en un punto de "
            "enganche. Enter crea el ramal; Esc cancela."),
        "m_clique_pontos": (
            "Haga clic en los puntos del eje. Enter o doble clic crea el "
            "ramal; Esc cancela."),
        "m_sel_para_bif": "Seleccione un ramal para definir la pieza de bifurcación.",
        "m_bif_gravada": "{nome}: bifurcación en {peca}.",
        "m_linhas_tubuladas": (
            "{n} tubo(s) creado(s) sobre las líneas seleccionadas. Las líneas "
            "de origen siguen en el modelo — bórrelas o cámbielas de capa."),
        "m_linhas_instrucao": (
            "Seleccione las líneas que serán los ejes y pulse de nuevo."),
        "m_erro_tubular": "No pude tubular las líneas: {erro}",
        "m_erro_propor": "No pude proponer las uniones: {erro}",
        "m_erro_regenerar": "No pude regenerar las piezas: {erro}",
        "m_erro_derivar": "(error al derivar: {erro})",
        "m_erro_salvar": "No pude guardar la lista: {erro}",
        "m_erro_pdf": "No pude generar el PDF: {erro}",
        "m_lista_salva": "Lista guardada en {caminho}",
        "m_pdf_salvo": "PDF guardado en {caminho}",
        "m_pdf": "PDF: {caminho}",
        "m_registro_inserido": "Válvula {tipo} DN{dn} insertada.",
        "m_peca_trocada": "Pieza cambiada por {nome}.",
        "m_clique_eixo": "Haga clic más cerca del eje de un ramal (hasta 15 cm).",
        "m_registro_lado": (
            "Haga clic en el eje. «Lado del volante» lo gira en 90°."),
        "m_transp_clique": (
            "Haga clic en el eje para insertar la curva de trasposición."),
        "m_transp_curto": "Tramo demasiado corto para la curva de trasposición.",
        "m_transp_ok": "{nome} insertada.",
        "m_caixa_clique": (
            "Haga clic en el punto de la caja. Si hay un CÍRCULO allí, la "
            "medida sale de su diámetro."),
        "m_caixa_sem_bitola": (
            "Medida no elegida para «{tipo}». Medidas: {opcoes}."),
        "m_caixa_ok": "{nome} insertada.",
        "m_caixa_falhou": (
            "No pude insertar «{tipo} {bitola}»: esa medida no está en el "
            "catálogo de ese tipo."),
        "m_selec_peca": "Seleccione una conexión (una pieza del ramal).",
        "m_qual_peca": "¿Qué pieza?",
        "m_peca_do_ramal": "Pieza de este ramal:",
        "m_sem_alternativa": "Ninguna alternativa para {nome} DN{dn}.",
        "m_nenhum_ramal": "Ningún ramal: los ramales están rectos.",
        "m_pecas_retas": "Ninguna pieza: los ramales están rectos o sin ángulo.",
        "m_encontros": "{n} encuentro(s) entre ramales -> tee.",
        "m_sem_ramal2": "Ningún ramal todavía. Cree las líneas y tubule.",
        "m_lista_completa": "Lista guardada en {pasta}. Incluye ListaMateriais.html (ábralo y cargue el JSON).",
        "m_lista_sem_html": "Lista guardada en {pasta}. NO se encontró ListaMateriais.html: cópielo a la carpeta.",
        "idioma": "Idioma",
        "idioma_dica": "Idioma de la interfaz. Sigue a IngeTrazo; cambiarlo aquí vale al instante.",
        "pdf_titulo": "Lista de materiales hidráulicos",
        "pdf_obra": "Obra",
        "pdf_gerado": "Generado el",
        "pdf_codigo": "Código",
        "pdf_descricao": "Descripción",
        "pdf_sist": "Sist.",
        "pdf_qtd": "Cant.",
        "pdf_un": "Un",
        "pdf_barras": "Barras 6m",
        "pdf_preco": "Precio un.",
        "pdf_totalcol": "Total",
        "pdf_total": "TOTAL DE MATERIALES",
        "pdf_sem_preco": "SIN PRECIO",
        "pdf_resumo": "Resumen económico",
        "pdf_por_ramal": "Por ramal",
        "pdf_ramal": "Ramal",
        "pdf_pecas": "Piezas",
        "cat_tubo": "Tubos",
        "cat_peca": "Conexiones",
        "cat_registro": "Válvulas",
        "cat_luva": "Manguitos",
        "cat_transposicao": "Curvas de trasposición",
        "cat_caixa": "Cajas",
        "m_sem_linha_cursor": "Ninguna línea bajo el cursor — usando el punto libre. Para seguir una línea, apunte a ella.",
        "m_eixo_inicio": "Eje {sis} DN{dn} ({modo}) — haga clic en el 1er punto.",
        "m_ponto1": "Haga clic en el 1er punto del eje.",
        "m_ponto2": "Haga clic en el 2º punto. Enter crea el tubo.",
        "m_pontos": "{n} puntos · {comp} m · Enter o doble clic crea el ramal.",
        "m_deslocamento": "Desplazamiento {x}; {y}; {z}",
        "m_comprimento": "Longitud {v} m",
        "m_nenhuma_peca": "Ninguna pieza creada: revise el catálogo y la medida.",
    },
    "en": {
        "titulo": "Hydraulic piping · v{versao}",
        "s1": "1 · Create piping",
        "s2": "2 · Fittings and joints",
        "s3": "3 · Insert part on the axis",
        "s4": "4 · Schedules and costing",
        "sr": "Pipe and fitting summary",
        "sistema_dn": "System and DN of the new run",
        "dn_mm": "Nominal diameter (mm)",
        "bt_linhas": "Pipe selected lines",
        "bt_seguir": "Follow existing line",
        "bt_aplicar": "Apply system/DN to the selected run(s)",
        "bt_materializar": "Create joints",
        "bt_regenerar": "Regenerate parts",
        "bt_alternativas": "Part alternatives",
        "bt_lista": "Save bill of materials (JSON/CSV)",
        "bt_pdf": "Generate bill of materials PDF",
        "bt_registro": "Insert valve on the axis",
        "bt_transp": "Insert crossover bend",
        "bt_caixa": "Insert pit (click the point)",
        "bifurcacao": "Branch fitting of this run:",
        "bif_y": "Wye",
        "bif_te": "Tee",
        "registro": "Valve",
        "lado_manopla": "Handle side",
        "acabamento": "Finish",
        "com_acab": "With finish",
        "sem_acab": "Without finish",
        "fixacao": "Connection (ball valve)",
        "roscavel": "Threaded",
        "soldavel": "Solvent-weld",
        "caixa": "Pit",
        "lado_transp": "Crossover bend side",
        "tubos_doc": "Pipes in the document",
        "pecas_titulo": "Parts (from the axis angles)",
        "juntas_titulo": "Detected joints",
        "sem_ramal": "No run yet. Use «Pipe selected lines».",
        "total_eixo": "Total axis: {v} m",
        "guia": (
            "HOW TO PROCEED\n"
            "1. Draw the run's axis LINES (Line tool) — they are the pipe "
            "path. One continuous line = one run.\n"
            "2. Select the lines and click «Pipe selected lines». Each path "
            "becomes a group «System · Run N».\n"
            "3. Fittings are DETECTED from the axis angles and created inside "
            "the run's group with «Create joints».\n"
            "4. For the bill of materials use «Save list» or «Generate PDF» — "
            "the files go to the .igz folder.\n"
            "5. PITS: draw a CIRCLE where the pit goes and click «Insert pit» "
            "— the circle's diameter sets the size."),
        "m_pecas_criadas": "{n} part(s) created.",
        "m_pecas_refeitas": "{n} part(s) rebuilt.",
        "m_sem_juntas_novas": (
            "No new joints — the existing ones are already created. To redo "
            "all of them use «Regenerate parts»."),
        "m_sel_sem_juntas": (
            "The selection has no new joints (there are {n} in the document)."),
        "m_sem_catalogo": (
            "{criadas} part(s) created. {faltando} joint(s) without a part in "
            "the catalogue: {tipos} DN{dns}."),
        "m_ramais": "{n} run(s) — {total} m: {nomes}",
        "m_ramal_criado": "Created «{nome}» — {comp} m of axis.",
        "m_selecione_linhas": (
            "Select the guide LINES (loose lines, no face). Face edges cannot "
            "be used as an axis."),
        "m_sem_ramal": "The selected lines do not form any run.",
        "m_nenhum_tubo": "No pipe created: the lines do not form a path.",
        "m_sel_nao_ramal": "The selection is not a run of this extension: {nomes}",
        "m_selecione_ramal": (
            "Select one or more run groups to change system and DN."),
        "m_escolha_sis_dn": "Choose system and DN before applying.",
        "m_aplicado": "System {sis} DN{dn} applied to {n} run(s).",
        "m_erro_aplicar": "Could not apply: {erro}",
        "m_erro_ferramenta": "Could not start the tool: {erro}",
        "m_mire_linha": (
            "Aim at a drawn LINE and click a snap point. Enter creates the "
            "run; Esc cancels."),
        "m_clique_pontos": (
            "Click the axis points. Enter or double click creates the run; "
            "Esc cancels."),
        "m_sel_para_bif": "Select a run to set its branch fitting.",
        "m_bif_gravada": "{nome}: branch fitting is {peca}.",
        "m_linhas_tubuladas": (
            "{n} pipe(s) created over the selected lines. The source lines "
            "stay in the model — delete them or move them to another layer."),
        "m_linhas_instrucao": "Select the lines that will be the axes and click again.",
        "m_erro_tubular": "Could not pipe the lines: {erro}",
        "m_erro_propor": "Could not propose the joints: {erro}",
        "m_erro_regenerar": "Could not regenerate the parts: {erro}",
        "m_erro_derivar": "(error deriving: {erro})",
        "m_erro_salvar": "Could not save the list: {erro}",
        "m_erro_pdf": "Could not generate the PDF: {erro}",
        "m_lista_salva": "List saved to {caminho}",
        "m_pdf_salvo": "PDF saved to {caminho}",
        "m_pdf": "PDF: {caminho}",
        "m_registro_inserido": "Valve {tipo} DN{dn} inserted.",
        "m_peca_trocada": "Part changed to {nome}.",
        "m_clique_eixo": "Click closer to a run's axis (up to 15 cm).",
        "m_registro_lado": "Click the axis. «Handle side» turns it by 90°.",
        "m_transp_clique": "Click the run's axis to insert the crossover bend.",
        "m_transp_curto": "Segment too short for the crossover bend.",
        "m_transp_ok": "{nome} inserted.",
        "m_caixa_clique": (
            "Click the pit's point. If there is a CIRCLE there, the size "
            "comes from its diameter."),
        "m_caixa_sem_bitola": "Size not chosen for «{tipo}». Sizes: {opcoes}.",
        "m_caixa_ok": "{nome} inserted.",
        "m_caixa_falhou": (
            "Could not insert «{tipo} {bitola}»: that size is not in the "
            "catalogue for that type."),
        "m_selec_peca": "Select a fitting (a part of the run).",
        "m_qual_peca": "Which part?",
        "m_peca_do_ramal": "Part of this run:",
        "m_sem_alternativa": "No alternative for {nome} DN{dn}.",
        "m_nenhum_ramal": "No joints: the runs are straight.",
        "m_pecas_retas": "No parts: the runs are straight or have no angle.",
        "m_encontros": "{n} meeting(s) between runs -> tee.",
        "m_sem_ramal2": "No run yet. Create the lines and pipe them.",
        "m_lista_completa": "List saved to {pasta}. Includes ListaMateriais.html (open it and load the JSON).",
        "m_lista_sem_html": "List saved to {pasta}. ListaMateriais.html was NOT found: copy it into the folder.",
        "idioma": "Language",
        "idioma_dica": "Interface language. Follows IngeTrazo; changing it here applies at once.",
        "pdf_titulo": "Hydraulic bill of materials",
        "pdf_obra": "Project",
        "pdf_gerado": "Generated on",
        "pdf_codigo": "Code",
        "pdf_descricao": "Description",
        "pdf_sist": "Syst.",
        "pdf_qtd": "Qty",
        "pdf_un": "Un",
        "pdf_barras": "6 m lengths",
        "pdf_preco": "Unit price",
        "pdf_totalcol": "Total",
        "pdf_total": "TOTAL MATERIALS",
        "pdf_sem_preco": "NO PRICE",
        "pdf_resumo": "Cost summary",
        "pdf_por_ramal": "By run",
        "pdf_ramal": "Run",
        "pdf_pecas": "Parts",
        "cat_tubo": "Pipes",
        "cat_peca": "Fittings",
        "cat_registro": "Valves",
        "cat_luva": "Couplings",
        "cat_transposicao": "Crossover bends",
        "cat_caixa": "Pits",
        "m_sem_linha_cursor": "No line under the cursor — using the free point. To follow a line, aim at it.",
        "m_eixo_inicio": "Axis {sis} DN{dn} ({modo}) — click the 1st point.",
        "m_ponto1": "Click the 1st point of the axis.",
        "m_ponto2": "Click the 2nd point. Enter creates the pipe.",
        "m_pontos": "{n} points · {comp} m · Enter or double click creates the run.",
        "m_deslocamento": "Offset {x}; {y}; {z}",
        "m_comprimento": "Length {v} m",
        "m_nenhuma_peca": "No part created: check the catalogue and the size.",
    },
}



def _ler_idioma_do_host(app=None) -> str:
    """O idioma do IngeTrazo.

    A fonte é ``core.i18n.current_language()`` — é ele que o menu
    *Janela ▸ Idioma* e as Preferências mudam (o app aplica na hora o que
    já está traduzido, e pede reinício para o resto). O IngeTrazo usa
    «en» como idioma-fonte; aqui cai em «pt» quando ele está em inglês?
    Não: se o usuário escolheu inglês, a extensão fala inglês.
    """
    try:
        from core.i18n import current_language
        codigo = current_language()
        if codigo:
            return codigo
    except Exception:  # noqa: BLE001
        pass
    try:
        v = getattr(app, "language", None)
        if isinstance(v, str) and v:
            return v
    except Exception:  # noqa: BLE001
        pass
    try:
        from PySide6.QtCore import QLocale
        nome = QLocale().name() or ""
        if nome:
            return nome
    except Exception:  # noqa: BLE001
        pass
    return IDIOMA_PADRAO


def idioma() -> str:
    """O idioma ativo nesta sessão."""
    return _idioma


def definir_idioma(codigo: str) -> str:
    """Troca o idioma da interface. Aceita «pt», «pt-BR», «es-AR», «en_US»."""
    global _idioma
    base = (codigo or "").replace("-", "_").split("_")[0].lower()
    _idioma = base if base in IDIOMAS else IDIOMA_PADRAO
    return _idioma


def tr(chave: str, **kwargs) -> str:
    """O texto ``chave`` no idioma ativo.

    ``tr("btn_materializar")`` → «Materializar juntas» / «Crear uniones» /
    «Create joints». Se houver placeholders ({n}, {dn}…), passe como
    argumento nomeado.
    """
    texto = (TEXTOS.get(_idioma) or {}).get(chave)
    if texto is None:
        texto = (TEXTOS.get("en") or {}).get(chave)
    if texto is None:
        texto = (TEXTOS.get("pt") or {}).get(chave, chave)
    if kwargs:
        try:
            return texto.format(**kwargs)
        except Exception:  # noqa: BLE001
            return texto
    return texto


#: Tipos de REGISTRO (válvula) inline. O registro interrompe a tubulação:
#: o trecho é partido no ponto e o tubo recua meia peça de cada lado.
REGISTROS = {
    "pressao": {"nome": "Registro de pressão", "acabamento": True,
                "dn": [20, 25, 32, 40, 50, 60], "sistema": ["AF", "AQ"]},
    "esfera": {"nome": "Registro de esfera", "acabamento": False,
               "fixacao": ["roscavel", "soldavel"],
               "dn": [20, 25, 32, 40, 50, 60], "sistema": ["AF", "AQ"]},
    "gaveta": {"nome": "Registro de gaveta", "acabamento": True,
               "dn": [20, 25, 32, 40, 50, 60], "sistema": ["AF", "AQ"]},
}

#: As luvas que acompanham CADA registro (bucha de latão + rosca).
LUVA_REGISTRO = ["luva-soldavel-bucha", "luva-soldavel-rosca"]

LUVA_NOMES = {
    "luva-soldavel-bucha": "Luva soldável c/ bucha de latão",
    "luva-soldavel-rosca": "Luva soldável c/ rosca",
}

REGISTROS_NOMES = {k: v["nome"] for k, v in REGISTROS.items()}

#: Nome do sistema no idioma ativo. Use esta função na INTERFACE; os
#: dicionários seguem em português porque são a CHAVE dos dados salvos
#: (mudar o nome quebraria os documentos já feitos).
NOME_SISTEMA = {
    "pt": {"AF": "Água fria", "AQ": "Água quente",
           "EG": "Esgoto", "PL": "Água pluvial"},
    "es": {"AF": "Agua fría", "AQ": "Agua caliente",
           "EG": "Desagüe", "PL": "Agua pluvial"},
    "en": {"AF": "Cold water", "AQ": "Hot water",
           "EG": "Drainage", "PL": "Rainwater"},
}


def camada_sistema(sis: str) -> str:
    """O nome da camada do sistema, no idioma ativo.

    A camada é o que o usuário vê na lista de camadas do IngeTrazo: em
    espanhol tem de dizer «Hidráulica · Agua fría», não «Hidráulica ·
    Água fria».
    """
    titulo = {"pt": "Hidráulica", "es": "Hidráulica", "en": "Plumbing"}
    nome = nome_sistema(sis)
    return f"{titulo.get(_idioma, 'Hidráulica')} · {nome}"


def nome_sistema(sis: str) -> str:
    """O nome do sistema no idioma ativo («Esgoto» / «Desagüe» / «Drainage»)."""
    return (NOME_SISTEMA.get(_idioma) or NOME_SISTEMA["pt"]).get(
        sis, sis)


def nome_peca(tipo: str) -> str:
    """O nome da peça no idioma ativo («Joelho 90°» / «Codo 90°» / «90° elbow»)."""
    tab = (NOMES_PECA.get(_idioma) or NOMES_PECA["pt"])
    if tipo in tab:
        return tab[tipo]
    return PECAS_NOMES.get(tipo, tipo)


def nome_registro(tipo: str) -> str:
    """O nome do registro no idioma ativo."""
    tab = (NOMES_REGISTRO.get(_idioma) or NOMES_REGISTRO["pt"])
    if tipo in tab:
        return tab[tipo]
    return REGISTROS_NOMES.get(tipo, tipo)


def nome_luva(cod: str) -> str:
    """O nome da luva no idioma ativo."""
    tab = (NOMES_LUVA.get(_idioma) or NOMES_LUVA["pt"])
    if cod in tab:
        return tab[cod]
    return LUVA_NOMES.get(cod, cod)


def nome_caixa(tipo: str) -> str:
    """O nome da caixa no idioma ativo (ex.: «Caixa de gordura» / «Fat trap»)."""
    tab = (NOMES_CAIXA.get(_idioma) or NOMES_CAIXA["pt"])
    if tipo in tab:
        return tab[tipo]
    return (CAIXAS.get(tipo) or {}).get("nome", tipo)


NOMES_CAIXA = {
    "pt": {},   # preenchido com CAIXAS no fim do módulo
    "es": {
        "sifonada": "Caja sifónica",
        "sifonada_giravel": "Caja sifónica giratoria",
        "gordura": "Caja de grasas",
        "inspecao": "Caja de inspección",
    },
    "en": {
        "sifonada": "Floor drain pit",
        "sifonada_giravel": "Swivel floor drain pit",
        "gordura": "Grease trap",
        "inspecao": "Inspection pit",
    },
}

NOMES_PECA = {
    "pt": {},   # preenchido com PECAS_NOMES no fim do módulo
    "es": {
        "joelho90": "Codo 90°",
        "joelho90_visita": "Codo 90° con registro",
        "joelho90_bucha": "Codo 90° c/ boquilla de latón",
        "curva90": "Curva 90°",
        "curva45": "Curva 45°",
        "curva135": "Curva 135°",
        "joelho45": "Codo 45°",
        "te": "Tee",
        "te_reducao": "Tee con reducción",
        "te_rosca": "Tee con rosca",
        "y": "Y",
        "y_reducao": "Y con reducción",
        "reducao": "Reducción",
        "luva": "Manguito",
        "luva_reducao": "Manguito de reducción",
        "bucha_reducao": "Boquilla de reducción",
        "cruzeta": "Cruz",
        "transposicao": "Curva de trasposición",
    },
    "en": {
        "joelho90": "90° elbow",
        "joelho90_visita": "90° elbow with cleanout",
        "joelho90_bucha": "90° elbow w/ brass bushing",
        "curva90": "90° bend",
        "curva45": "45° bend",
        "curva135": "135° bend",
        "joelho45": "45° elbow",
        "te": "Tee",
        "te_reducao": "Reducing tee",
        "te_rosca": "Threaded tee",
        "y": "Wye",
        "y_reducao": "Reducing wye",
        "reducao": "Reducer",
        "luva": "Coupling",
        "luva_reducao": "Reducing coupling",
        "bucha_reducao": "Reducing bushing",
        "cruzeta": "Cross",
        "transposicao": "Crossover bend",
    },
}

NOMES_REGISTRO = {
    "pt": {},   # preenchido com REGISTROS_NOMES no fim do módulo
    "es": {"pressao": "Válvula de presión",
           "esfera": "Válvula de esfera",
           "gaveta": "Válvula de compuerta"},
    "en": {"pressao": "Pressure valve",
           "esfera": "Ball valve",
           "gaveta": "Gate valve"},
}

NOMES_LUVA = {
    "pt": {},
    "es": {"luva-soldavel-bucha": "Manguito soldable c/ boquilla de latón",
           "luva-soldavel-rosca": "Manguito soldable con rosca"},
    "en": {"luva-soldavel-bucha": "Solvent coupling w/ brass bushing",
           "luva-soldavel-rosca": "Solvent coupling w/ thread"},
}


#: Sistemas de tubulação (NBR 5626: água fria e água quente; NBR 8160: esgoto).
SISTEMAS = {
    "AF": {"nome": "Água fria", "cor": (0.16, 0.42, 0.78, 1.0),
           "camada": "Hidráulica · Água fria", "ifc": "IfcPipeSegment"},
    "AQ": {"nome": "Água quente", "cor": (0.80, 0.24, 0.16, 1.0),
           "camada": "Hidráulica · Água quente", "ifc": "IfcPipeSegment"},
    "EG": {"nome": "Esgoto", "cor": (0.40, 0.36, 0.32, 1.0),
           "camada": "Hidráulica · Esgoto", "ifc": "IfcPipeSegment"},
    "PL": {"nome": "Água pluvial", "cor": (0.20, 0.60, 0.55, 1.0),
           "camada": "Hidráulica · Água pluvial", "ifc": "IfcPipeSegment"},
}

#: Diâmetros nominais comerciais do PVC (mm).
DNS = [20, 25, 32, 40, 50, 60, 75, 100, 150]

#: Espessura de parede assumida para o tubo soldável/esgoto, em mm — só
#: para dar corpo à geometria; não é dimensionamento (v0.1).
ESPESSURA_PAREDE_MM = {
    "AF": {20: 2.0, 25: 2.0, 32: 2.4, 40: 2.4, 50: 2.4, 60: 2.4},
    "AQ": {20: 2.0, 25: 2.0, 32: 2.4, 40: 2.4, 50: 2.4, 60: 2.4},
    "EG": {40: 2.0, 50: 2.0, 75: 2.8, 100: 3.2, 150: 4.0},
    "PL": {40: 2.0, 50: 2.0, 75: 2.8, 100: 3.2, 150: 4.0},
}


def _cor(sis: str):
    """A cor do sistema (tupla RGBA 0–1)."""
    return SISTEMAS[sis]["cor"]


def _nome_sistema(sis: str) -> str:
    return SISTEMAS[sis]["nome"]


def _garantir_camada_ramal(scene, sis: str, ramal: str) -> str | None:
    """A camada de UM ramal — ``Hidráulica · Água fria · AF Ramal 1``.

    Camada por ramal, não só por sistema: numa obra com seis ramais de água
    fria, «Ramal 5» é o que se quer isolar para conferir, medir ou levar à
    prancha. O nome começa pelo sistema para que a lista de camadas fique
    agrupada e o filtro do navegador ache todos os ramais de uma vez.
    """
    nome = f"{camada_sistema(sis)} · {ramal}"
    try:
        existentes = {ly.name for ly in scene.layers}
    except Exception:  # noqa: BLE001 — host sem camadas
        return None
    if nome in existentes:
        return nome
    try:
        from core.layers import Layer
        # Cor do sistema, para a camada dizer a que sistema pertence.
        r, g, b = SISTEMAS[sis]["cor"][:3]
        try:
            scene.layers.append(Layer(nome, color=(r, g, b)))
        except TypeError:                 # construtor sem `color`
            scene.layers.append(Layer(nome))
        return nome
    except Exception:  # noqa: BLE001
        return None


#: Peças que a malha do ramal carrega, e a que ângulo entre trechos cada uma
#: corresponde. O ângulo medido é o DESVIO da direção: 0° = segue reto,
#: 90° = faz a curva de um joelho.
#:
#: A tabela é a mesma que o projetista aplica à mão no ``Hidráulica.txt``
#: («Ramal 5 — 19 cotovelos, 6 conexões TÊ»), com a tolerância de ±22,5°
#: que divide a meia-volta em quatro faixas iguais. Sem ela, um L desenhado
#: com 1° de erro de snap contaria como joelho E como curva.
PECAS_POR_ANGULO = [
    # (desvio mínimo, desvio máximo, código, nome)
    (0.0, 22.5, None, None),                    # reto: nenhuma peça
    (22.5, 67.5, "curva45", "Curva 45°"),
    (67.5, 112.5, "joelho90", "Joelho 90°"),
    (112.5, 157.5, "curva135", "Curva 135° (retorno)"),
    (157.5, 180.0, None, "Retorno 180°"),
]

#: Códigos que entram no orçamento (nome curto → nome de exibição).
PECAS_NOMES = {
    "curva45": "Curva 45°",
    "joelho45": "Joelho 45°",
    "curva90": "Curva 90°",
    "joelho90": "Joelho 90°",
    "curva135": "Curva 135°",
    "y": "Junção Y",
    "y_reducao": "Junção Y com redução",
    "te": "Tê",
    "te_reducao": "Tê com redução",
    "te_rosca": "Tê com rosca",
    "transposicao": "Curva de transposição",
    "reducao": "Redução",
    "luva": "Luva",
    "cruzeta": "Cruzeta",
    "joelho90_visita": "Joelho 90° com visita",
    "joelho90_bucha": "Joelho 90° s/ bucha de latão",
}

#: Peças que podem substituir uma peça no mesmo ponto (mesmo ângulo, outra
#: família). É o que o botão «Alternativas» oferece: trocar um joelho 90 por
#: uma curva 90 (raio longo), um joelho 45 por uma curva 45, um tê por uma Y.
EQUIVALENCIAS = {
    "joelho90": ["curva90"],
    "curva90": ["joelho90"],
    "joelho45": ["curva45"],
    "curva45": ["joelho45"],
    "te": ["y"],
    "y": ["te"],
    "te_reducao": ["y_reducao"],
    "y_reducao": ["te_reducao"],
    "luva": [],
    "reducao": [],
}

#: Quanto o desvio pode fugir do valor nominal e ainda ser a peça nominal.
#: Meia faixa de 22,5° para cada lado.
TOL_ANGULO = 22.5

#: Tolerância espacial para considerar que dois ramais se ENCONTRAM num nó
#: (mesmo ponto, em metros). 1 cm é apertado demais: ao descer um ramal à
#: mão sobram alguns centímetros e a junção «desaparece». 10 cm absorve o
#: ajuste manual sem juntar ramais paralelos (que ficam a 20 cm ou mais).
TOL_ENCONTRO = 0.10

#: Abaixo deste desvio, duas arestas que se encontram no nó formam um trecho
#: que PASSA RETO. É o que distingue o tê da Y: o tê tem duas aberturas
#: colineares (180°) e o ramo saindo a 90°; a Y não tem par colinear, o ramo
#: sai a ~45°. O critério é geométrico — a peça é a que o desenho mostra.
TOL_RETO = 22.5

#: A partir deste ângulo do ramo com o trecho que passa, a peça é tê.
#: 67,5° é o ponto médio entre os 45° da Y e os 90° do tê — o mesmo corte que
#: separa a curva de 45° do joelho de 90° na tabela de peças.
TOL_TÊ = 67.5


def _chave(p) -> tuple:
    """A chave de um nó para soldar pontas coincidentes."""
    return tuple(round(c, 4) for c in p)


def trechos_unicos(nos) -> list:
    """Os TRECHOS de um eixo, sem as repetições do percurso.

    O percurso que a geometria usa é contínuo: para desenhar um ramal com
    bifurcação ele passa pelo nó da bifurcação, vai até o fim de um braço,
    **volta** ao nó e segue para o outro braço. Isso é certo para o traço e
    desastroso para os dados — o eixo vira um palíndromo, com cada trecho
    duas vezes.

    Aqui cada par ``(a, b)`` aparece uma vez só. A soma destes trechos é o
    comprimento real do ramal; e é sobre eles (não sobre o percurso) que o
    grau de cada nó — e portanto a peça — é contado.
    """
    vistos = set()
    saida = []
    for a, b in zip(nos, nos[1:]):
        ka, kb = _chave(a), _chave(b)
        if ka == kb:
            continue
        seg = (ka, kb) if ka < kb else (kb, ka)
        if seg in vistos:
            continue
        vistos.add(seg)
        saida.append((tuple(a), tuple(b)))
    return saida


def _par(t):
    """``(a, b)`` de um trecho, no formato novo (dict) ou antigo (par)."""
    if isinstance(t, dict):
        return t.get("a"), t.get("b")
    return t[0], t[1]


def comprimento_trechos(trechos) -> float:
    """A soma do comprimento dos trechos (o comprimento REAL do ramal)."""
    total = 0.0
    for t in trechos:
        a, b = _par(t)
        total += ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
                  + (b[2] - a[2]) ** 2) ** 0.5
    return total


def trechos_do_ramal(dados) -> list:
    """Os trechos de um ramal no formato da v4: ``[{"a", "b", "dn"}]``.

    Aceita os formatos antigos (v2/v3), em que o DN era do RAMAL e os
    trechos eram pares ``(a, b)``: aí o DN do ramal é aplicado a todos os
    trechos. É o que permite ler um ``.igz`` antigo sem migrá-lo.

    O DN por trecho é o que torna a peça ADAPTATIVA: quando o diâmetro muda
    no meio do ramal, é ali que nasce a redução — e não numa peça escolhida
    à mão.
    """
    brutos = dados.get("trechos")
    dn_ramal = int(dados.get("dn") or 0)
    saida = []
    if isinstance(brutos, list) and brutos:
        for t in brutos:
            a, b = _par(t)
            if a is None or b is None:
                continue
            dn = int(t.get("dn") or dn_ramal) if isinstance(t, dict) else dn_ramal
            saida.append({"a": tuple(a), "b": tuple(b), "dn": dn})
        return saida
    for a, b in trechos_unicos(dados.get("nos") or []):
        saida.append({"a": tuple(a), "b": tuple(b), "dn": dn_ramal})
    return saida


def _desvio(a, b, c) -> float:
    """O desvio, em graus, da direção ``a→b`` para a direção ``b→c``.

    0° = continua reto; 90° = vira em ângulo reto; 180° = volta pelo mesmo
    caminho. É o ângulo que decide a peça num nó interior.
    """
    import math
    va = QVector3D(b[0] - a[0], b[1] - a[1], b[2] - a[2])
    vb = QVector3D(c[0] - b[0], c[1] - b[1], c[2] - b[2])
    if va.length() < 1e-9 or vb.length() < 1e-9:
        return 0.0
    cos = QVector3D.dotProduct(va.normalized(), vb.normalized())
    cos = max(-1.0, min(1.0, cos))
    return math.degrees(math.acos(cos))


def _peca_no_angulo(desvio: float):
    """A peça que corresponde a ``desvio`` graus, ou ``None`` se for reto."""
    for lo, hi, codigo, _nome in PECAS_POR_ANGULO:
        if lo <= desvio < hi:
            return codigo
    # 180° exatos caem na última faixa aberta
    return PECAS_POR_ANGULO[-1][2]


def _ramo_axial(adj, k, ponto_de, dn_no=None, dn=25) -> bool:
    """O ramo de MENOR diâmetro entra AXIALMENTE (colinear com um dos outros)?

    É o caso do joelho com visita: os dois tubos maiores formam o cotovelo
    e o menor entra na ponta, alinhado com um deles.
    """
    viz = sorted(adj[k])
    if len(viz) < 3:
        return False
    iv = min(range(len(viz)),
             key=lambda i: dn_no.get(_chave(viz[i]), dn) if dn_no else 0)
    w = ponto_de[viz[iv]]
    for j in range(len(viz)):
        if j == iv:
            continue
        d = _desvio(ponto_de[viz[j]], ponto_de[k], w)
        # colinear vale nos dois sentidos (0° ou 180°)
        if d <= TOL_RETO or d >= 180.0 - TOL_RETO:
            return True
    return False


def _peca_pelos_pontos(pontos, p0, peca_bif) -> str:
    """A peça de um nó de grau >= 3, pelos PONTOS das arestas que ali chegam.

    O critério é o **ângulo do ramo**, não a preferência do ramal:

    * o par de arestas mais colinear é o trecho que PASSA;
    * a aresta que sobra é o RAMO;
    * ramo a ~90° do trecho que passa = **tê**; ramo a ~45° = **Y**.

    Sem par colinear (Y simétrica, três aberturas a 120°), é Y — ou tê se o
    projetista pediu (ventilação). O corte de 67,5° é o mesmo que separa a
    curva de 45° do joelho de 90° na tabela de peças.
    """
    pts = list(dict.fromkeys(tuple(p) for p in pontos))
    pediu_te = str(peca_bif).upper() == "TE"
    if len(pts) < 2:
        return "te" if pediu_te else "y"
    melhor = None
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            d = _desvio(pts[i], p0, pts[j])
            if melhor is None or d < melhor[0]:
                melhor = (d, pts[i], pts[j])
    d_reto, a, b = melhor
    if d_reto > TOL_RETO:
        return "te" if pediu_te else "y"
    ramos = [p for p in pts if p != a and p != b]
    if not ramos:
        return "te"
    # O ângulo do ramo é o MENOR dos dois lados do trecho que passa: num
    # ramo a 45° desenhado a partir de um lado, medir do outro extremo daria
    # 135° e classificaria como tê.
    ang = min(min(_desvio(a, p0, r), _desvio(b, p0, r)) for r in ramos)
    # ramo AXIAL: é uma derivação no mesmo eixo (o joelho com VISITA só é
    # escolhido depois, quando os DN confirmam: dois maiores + um menor)
    if ang <= TOL_RETO:
        return "te"
    return "te" if ang >= TOL_TÊ else "y"


def _peca_do_no(adj, k, ponto_de, peca_bif) -> str:
    """A peça de um nó de grau >= 3 (ver ``_peca_pelos_pontos``)."""
    return _peca_pelos_pontos([ponto_de[v] for v in (adj.get(k) or ())],
                              ponto_de[k], peca_bif)


def _cruzamento_trechos(ta, tb):
    """Ponto onde dois trechos se CRUZAM de fato, ou ``None``.

    Resolvido por ÁLGEBRA, não por amostragem: a amostragem (101×101 por
    par de segmentos) levava 2,3 s num documento pequeno e travava o app.
    Aqui é o ponto de menor distância entre dois segmentos (o caso clássico
    de Ericson), com o teste de domínio — O(1) por par.
    """
    import math

    p1 = ta["a"]
    q1 = ta["b"]
    p2 = tb["a"]
    q2 = tb["b"]
    d1 = [q1[k] - p1[k] for k in range(3)]
    d2 = [q2[k] - p2[k] for k in range(3)]
    r = [p1[k] - p2[k] for k in range(3)]
    a = sum(d1[k] * d1[k] for k in range(3))
    e = sum(d2[k] * d2[k] for k in range(3))
    f = sum(d2[k] * r[k] for k in range(3))
    if a <= 1e-12 and e <= 1e-12:
        s = t = 0.0
    elif a <= 1e-12:
        s, t = 0.0, min(max(f / e, 0.0), 1.0)
    else:
        c = sum(d1[k] * r[k] for k in range(3))
        if e <= 1e-12:
            t, s = 0.0, min(max(-c / a, 0.0), 1.0)
        else:
            b = sum(d1[k] * d2[k] for k in range(3))
            denom = a * e - b * b
            s = (min(max((b * f - c * e) / denom, 0.0), 1.0)
                 if denom > 1e-12 else 0.0)
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, min(max(-c / a, 0.0), 1.0)
            elif t > 1.0:
                t, s = 1.0, min(max((b - c) / a, 0.0), 1.0)
    c1 = [p1[k] + d1[k] * s for k in range(3)]
    c2 = [p2[k] + d2[k] * t for k in range(3)]
    dist = math.dist(c1, c2)
    # 5 mm: o ajuste manual deixa o ramal «encostando» sem tocar
    if dist <= 0.005:
        return tuple((c1[k] + c2[k]) / 2.0 for k in range(3))
    return None


def _tem_no_em(p, trecho, tol: float = 0.002) -> bool:
    """Se ``p`` coincide com uma ponta do trecho (é nó do traçado)."""
    import math

    return (math.dist(tuple(p), tuple(trecho["a"])) <= tol or
            math.dist(tuple(p), tuple(trecho["b"])) <= tol)


def _caixa(t) -> tuple:
    """Caixa delimitadora de um trecho (min_x, min_y, min_z, max_x, ...)."""
    a, b = t["a"], t["b"]
    return (min(a[0], b[0]), min(a[1], b[1]), min(a[2], b[2]),
            max(a[0], b[0]), max(a[1], b[1]), max(a[2], b[2]))


def _caixas_longe(c1, c2, tol: float = 0.01) -> bool:
    """Se as duas caixas estão longe (mais de ``tol``) — nem vale testar."""
    return (c1[0] > c2[3] + tol or c2[0] > c1[3] + tol or
            c1[1] > c2[4] + tol or c2[1] > c1[4] + tol or
            c1[2] > c2[5] + tol or c2[2] > c1[5] + tol)


def _partir_por_cruzamento(ramais) -> list:
    """Parte os trechos onde um ramal cruza o outro (não numa ponta).

    Sem isto, um ramal que sobre e encontra outro passando por cima gerava
    ZERO junção: nenhum dos dois tinha nó naquele ponto.
    """
    import math

    def trechos_de(r):
        if len(r) >= 6 and r[5]:
            return [{"a": _par(t)[0], "b": _par(t)[1],
                     "dn": int(t.get("dn") or r[2]) if isinstance(t, dict)
                     else r[2]} for t in r[5]]
        return [{"a": a, "b": b, "dn": r[2]} for a, b in trechos_unicos(r[3])]

    lista = [trechos_de(r) for r in ramais]
    caixas = [[_caixa(t) for t in tr] for tr in lista]

    def _geral(idx):
        cs = caixas[idx]
        if not cs:
            return None
        return (min(c[0] for c in cs), min(c[1] for c in cs),
                min(c[2] for c in cs), max(c[3] for c in cs),
                max(c[4] for c in cs), max(c[5] for c in cs))

    # cortes[i][k] = pontos onde o trecho k do ramal i deve ser partido
    cortes = [[[] for _ in tr] for tr in lista]
    for i in range(len(lista)):
        gi = _geral(i)
        if gi is None:
            continue
        for j in range(i + 1, len(lista)):
            gj = _geral(j)
            if gj is None:
                continue
            # se nem as caixas gerais se tocam, os dois ramais não se
            # encontram em lugar nenhum: pula o par inteiro
            if _caixas_longe(gi, gj):
                continue
            for ki, ti in enumerate(lista[i]):
                ci = caixas[i][ki]
                for kj, tj in enumerate(lista[j]):
                    if _caixas_longe(ci, caixas[j][kj]):
                        continue
                    p = _cruzamento_trechos(ti, tj)
                    if p is None:
                        continue
                    # não partir em cima de um nó que JÁ existe (é do
                    # traçado, não um cruzamento)
                    if not _tem_no_em(p, ti):
                        cortes[i][ki].append(p)
                    if not _tem_no_em(p, tj):
                        cortes[j][kj].append(p)

    for i, tr in enumerate(lista):
        novos = []
        for k, t in enumerate(tr):
            ps = cortes[i][k]
            if not ps:
                novos.append(t)
                continue
            pts = [tuple(t["a"])] + sorted(
                {_chave(p): tuple(p) for p in ps}.values(),
                key=lambda p: math.dist(tuple(t["a"]), p)) + [tuple(t["b"])]
            for n in range(len(pts) - 1):
                novos.append({"a": pts[n], "b": pts[n + 1], "dn": t["dn"]})
        lista[i] = novos

    saida = []
    for r, tr in zip(ramais, lista):
        # o `nos` do ramal vira o percurso dos trechos, em ordem (sem os
        # pontos repetidos que o desenho à mão deixa)
        novos = []
        for t in tr:
            for p in (tuple(t["a"]), tuple(t["b"])):
                if not novos or _chave(novos[-1]) != _chave(p):
                    novos.append(p)
        saida.append((r[0], r[1], r[2], novos, r[4], tr))
    return saida


def _fundir_pontas_proximas(ramais) -> list:
    """Une pontas de ramais DIFERENTES que estão a menos de ``TOL_ENCONTRO``.

    Ao ajustar o desenho à mão, um ramal fica 5–10 cm longe do outro e a
    junção some. Aqui os dois nós viram UM (o ponto médio), e o encontro é
    detectado como se tivessem sido desenhados encostados.

    ``ramais`` = ``[(codigo, sistema, dn, nos[, peca_bif[, trechos]])]``.
    Devolve a mesma lista, com os pontos ajustados.
    """
    import math

    # pontas (grau 1) de cada ramal, com o ramal de origem
    pontas = []
    for idx, r in enumerate(ramais):
        nos = r[3]
        tried = trechos_unicos(nos)
        if not tried:
            continue
        grau: dict = {}
        for a, b in tried:
            grau[_chave(a)] = grau.get(_chave(a), 0) + 1
            grau[_chave(b)] = grau.get(_chave(b), 0) + 1
        for p in nos:
            if grau.get(_chave(p)) == 1:
                pontas.append((idx, tuple(p)))

    # pares de pontas MUITO próximas, de ramais distintos
    fundidos = {}
    for i in range(len(pontas)):
        for j in range(i + 1, len(pontas)):
            ia, pa = pontas[i]
            ib, pb = pontas[j]
            if ia == ib:
                continue
            d = math.dist(pa, pb)
            if d > TOL_ENCONTRO:
                continue
            meio = tuple((pa[k] + pb[k]) / 2.0 for k in range(3))
            fundidos[pa] = meio
            fundidos[pb] = meio

    if not fundidos:
        return ramais

    saida = []
    for r in ramais:
        nos = [fundidos.get(tuple(p), tuple(p)) for p in r[3]]
        if len(r) >= 6 and r[5]:
            tr = []
            for t in r[5]:
                a, b = _par(t)
                d = int(t.get("dn") or r[2]) if isinstance(t, dict) else r[2]
                tr.append({"a": fundidos.get(tuple(a), tuple(a)),
                           "b": fundidos.get(tuple(b), tuple(b)), "dn": d})
            saida.append(r[:3] + (nos, r[4], tr))
        else:
            saida.append(r[:3] + (nos,) + tuple(r[4:]))
    return saida


def derivar_pecas(ramais, nos_por_ramal=None) -> dict:
    """As peças de um ou mais ramais, derivadas dos ângulos dos seus eixos.

    ``ramais`` é uma lista de ``(codigo_ramal, sistema, dn, nos)``; ``nos`` é
    a lista de pontos do eixo. Devolve::

        {
          "pecas": {"joelho90": 19, "curva45": 23, ...},   # total por código
          "por_ramal": {"Ramal 1": {"joelho90": 2, ...}, ...},
          "detalhe": [ {"ramal", "no", "desvio", "peca"}, ... ],
          "extremos": [ {"ramal", "ponta", "dn"}, ... ],
          "encontros": [ {"ramais": [a, b], "ponto", "dn"}, ... ],
        }

    Regras, que são as do projeto:

    * **Nós de grau 2** geram uma peça pelo desvio de direção entre os
      trechos: curva 45°, joelho 90°, etc.
    * **Nós de grau 3** (bifurcação) geram uma DERIVAÇÃO **dentro do próprio
      ramal**: é o caso do lavatório e da caixa acoplada saindo do mesmo
      ramal de água fria. A peça é **Y** por padrão — que é o correto em
      esgoto por gravidade, pela NBR 8160 — ou **tê**, quando o ramal é de
      ventilação ou o projetista assim decidir (ver ``ramais`` →
      ``peca_bifurcacao``).
    * **Nós de grau 4** (cruzamento) geram duas derivações.
    * **Entre ramais distintos** que se tocam no mesmo ponto, também há
      derivação — mesma regra.
    * **Extremos** (grau 1) não geram peça: ali vai registro, torneira ou a
      ligação à rede, que são itens de outra lista.

    ``ramais`` aceita uma 4-tupla ``(codigo, sistema, dn, nos)``, uma
    5-tupla com ``peca_bifurcacao`` (``"Y"``, o padrão, ou ``"TE"``) ou uma
    6-tupla com ``trechos`` (``[{"a", "b", "dn"}]``, v4) — é ela que faz o DN
    de cada trecho valer, e portanto a redução aparecer sozinha.
    """
    import math

    # Normaliza as entradas: (codigo, sistema, dn, nos[, peca_bif[, trechos]]).
    # A peça de bifurcação é "Y" por padrão — o correto em esgoto e água
    # pluvial por gravidade (NBR 8160: a Y conduz o fluxo no sentido do
    # escoamento) — e "TE" quando o projetista manda, como na ventilação,
    # onde o ramal sobe a 90° do coletor.
    #
    # ``trechos`` (v4) traz o DN de CADA trecho; sem ele, o DN do ramal vale
    # para todos (v2/v3). É o que faz a redução aparecer sozinha quando o
    # diâmetro muda no meio do traçado.
    _ramais_com_bif: list = []
    for entrada in ramais:
        codigo, sistema, dn, nos = entrada[:4]
        peca_bif = entrada[4] if len(entrada) >= 5 else "Y"
        trechos = entrada[5] if len(entrada) >= 6 else None
        _ramais_com_bif.append((codigo, sistema, dn, nos, peca_bif, trechos))
    ramais = _ramais_com_bif
    sis_de = {c: s for c, s, _d, _n, _p, _t in _ramais_com_bif}

    # 1. FUNDIR pontas de ramais diferentes que ficaram a poucos centímetros
    #    (o usuário desceu o ramal à mão e a junção «desaparecia»). O nó
    #    unificado é o ponto médio, e aparece nos DOIS ramais.
    _ramais_com_bif = _fundir_pontas_proximas(_ramais_com_bif)
    # 2. PARTIR trechos no ponto onde um ramal CRUZA outro (no meio, não na
    #    ponta): os dois passam a ter um nó ali e a derivação é detectada.
    _ramais_com_bif = _partir_por_cruzamento(_ramais_com_bif)
    # daqui para baixo vale a lista AJUSTADA (com as pontas fundidas e os
    # nós de cruzamento) — usar a original deixava tudo sem efeito
    ramais = _ramais_com_bif

    total: dict = {}
    por_ramal: dict = {}
    detalhe: list = []
    extremos: list = []
    # nó (x, y, z arredondado) -> [(ramal, dn, ponto)]
    ocorrencias: dict = {}
    # (ramal, nó) -> grau DENTRO daquele ramal. Serve para saber, num
    # encontro, qual ramal tem ali a sua PONTA (grau 1): é nele que a peça
    # de derivação pertence.
    _grau_no_ponto: dict = {}

    for entrada in ramais:
        codigo, sistema, dn, nos, peca_bif, trechos = entrada[:6]
        nos = [tuple(p) for p in nos]
        if len(nos) < 2:
            continue
        contagem: dict = {}
        # Grafo do ramal: nó -> vizinhos, montado sobre os TRECHOS ÚNICOS.
        #
        # Isto é o que faltava. O percurso gravado em ``nos`` serve à
        # geometria e passa duas vezes por cada braço; somar grau sobre ele
        # dava grau 4 em quase todo nó e tudo virava «bifurcação» (21 Y em
        # vez de 5+4+7 joelhos). O grau tem de ser contado sobre o grafo
        # real, onde cada trecho aparece uma vez.
        #
        # ``trechos`` (v4) já vem com o DN de cada um; sem ele, monta-se do
        # eixo com o DN do ramal (v2/v3).
        if not trechos:
            trechos = [{"a": a, "b": b, "dn": dn}
                       for a, b in trechos_unicos(nos)]
        if not trechos:
            continue
        # O DN de cada nó é o do trecho que CHEGA ali. Numa mudança de
        # bitola no meio do ramal, é isto que faz nascer a redução.
        dn_no: dict = {}
        for t in trechos:
            a, b = _par(t)
            d = int(t.get("dn") or dn) if isinstance(t, dict) else dn
            ka, kb = _chave(a), _chave(b)
            dn_no.setdefault(ka, d)
            dn_no[kb] = d
        adj: dict = {}
        for t in trechos:
            a, b = _par(t)
            ka, kb = _chave(a), _chave(b)
            adj.setdefault(ka, set()).add(kb)
            adj.setdefault(kb, set()).add(ka)
        ponto_de = {}
        for t in trechos:
            a, b = _par(t)
            ponto_de.setdefault(_chave(a), a)
            ponto_de.setdefault(_chave(b), b)
        graus = {k: len(v) for k, v in adj.items()}
        for k, gr in graus.items():
            _grau_no_ponto[(codigo, k)] = gr

        # Extremos: nós de grau 1.
        for k, gr in graus.items():
            if gr == 1:
                extremos.append({"ramal": codigo, "ponta": "",
                                 "dn": dn_no.get(k, dn),
                                 "ponto": ponto_de[k]})
        for k in adj:
            ocorrencias.setdefault(k, []).append(
                (codigo, dn_no.get(k, dn), ponto_de[k],
                 tuple(ponto_de[v] for v in sorted(adj[k]))))

        for k, grau in sorted(graus.items()):
            p = ponto_de[k]
            if grau >= 3:
                # BIFURCAÇÃO. A peça é a que o DESENHO mostra: ramo a 90° de
                # um trecho que passa reto = tê; ramo a ~45° = Y. A
                # preferência do ramal só desempata geometria ambígua.
                peca = _peca_do_no(adj, k, ponto_de, peca_bif)
                lados_raw = [dn_no.get(_chave(v), dn) for v in adj[k]]
                lados = sorted(set(lados_raw))
                # DOIS tubos de MAIOR diâmetro + um MENOR: o menor entra
                # axialmente na ponta da curva — é o JOELHO COM VISITA,
                # não um tê de redução.
                if (len(lados) > 1 and lados_raw.count(lados[-1]) >= 2
                        and _ramo_axial(adj, k, ponto_de, dn_no, dn)):
                    peca = "joelho90_visita"
                # DN diferente no encontro: a peça é a derivação COM
                # redução — e ela existe comercialmente (y/tê com redução).
                elif len(lados) > 1:
                    peca = "te_reducao" if peca == "te" else "y_reducao"
                n_pecas = max(1, grau - 2)
                detalhe.append({"ramal": codigo, "no": p,
                                "desvio": 90.0, "peca": peca,
                                "dn": lados[0], "dn_lados": lados,
                                "vizinhos": [ponto_de[v]
                                             for v in sorted(adj[k])],
                                "dns": [dn_no.get(_chave(v), dn)
                                        for v in sorted(adj[k])],
                                "sistema": sistema,
                                "bifurcacao": True, "grau": grau})
                contagem[peca] = contagem.get(peca, 0) + n_pecas
                total[peca] = total.get(peca, 0) + n_pecas
                continue
            if grau != 2:
                continue                 # grau 1: ponta, sem peça
            viz = sorted(adj[k])
            d = _desvio(ponto_de[viz[0]], p, ponto_de[viz[1]])
            peca = _peca_no_angulo(d)
            # Mudança de bitola no meio do ramal: a redução é a peça do nó.
            # Se além da redução há desvio, o catálogo oferece a peça
            # combinada (joelho/c curva com redução) — por ora, a redução
            # manda, e o desvio fica no detalhe.
            dns_lados = sorted({dn_no.get(_chave(v), dn) for v in viz})
            if len(dns_lados) > 1:
                detalhe.append({"ramal": codigo, "no": p,
                                "desvio": round(d, 1), "peca": "reducao",
                                "dn": dns_lados[0],
                                "dn_lados": dns_lados,
                                "vizinhos": [ponto_de[v] for v in viz],
                                "dns": dns_lados,
                                "sistema": sistema,
                                "angulo": round(d, 1)})
                contagem["reducao"] = contagem.get("reducao", 0) + 1
                total["reducao"] = total.get("reducao", 0) + 1
                continue
            detalhe.append({"ramal": codigo, "no": p,
                            "desvio": round(d, 1), "peca": peca,
                            "dn": dn_no.get(k, dn),
                            "vizinhos": [ponto_de[v] for v in viz],
                            "dns": [dn_no.get(_chave(v), dn) for v in viz],
                            "sistema": sistema})
            if peca:
                contagem[peca] = contagem.get(peca, 0) + 1
                total[peca] = total.get(peca, 0) + 1
        if contagem:
            por_ramal[codigo] = contagem

    # Encontros entre ramais distintos: o mesmo ponto tocado por dois ramais.
    # É a derivação que o usuário desenhou como um ramal chegando no outro.
    # A peça segue a mesma regra da bifurcação interna: Y por padrão, tê
    # quando o ramal declarar TE.
    encontros = []
    for k, lista in ocorrencias.items():
        ramais_no_ponto = {cod for cod, _dn, _p, _ns in lista}
        if len(ramais_no_ponto) < 2:
            continue
        dns_lados = sorted({dn for _c, dn, _p, _ns in lista})
        cods = sorted(ramais_no_ponto)
        # Três ramais no mesmo ponto: duas derivações (nó de cruzamento).
        n_deriv = max(1, len(cods) - 1)
        # A peça do encontro também é GEOMÉTRICA: se um ramal passa reto por
        # ali e outro chega a 90°, é um tê — não uma Y.
        p0 = lista[0][2]
        pontos, dns_pontos = [], []
        for _c, d, _p, ns in lista:
            pontos.extend(ns)
            dns_pontos.extend([d] * len(ns))
        # A preferência do ramal (TE) só entra quando a geometria não decide.
        pediu_te = any(str(pb).upper() == "TE"
                       for c, _d, _p, _n, pb, _t in _ramais_com_bif
                       if c in cods)
        peca = _peca_pelos_pontos(pontos, p0, "TE" if pediu_te else "Y")
        # DOIS tubos de MAIOR diâmetro + um MENOR que entra AXIALMENTE:
        # é o JOELHO COM VISITA (o menor entra na ponta da curva).
        axial = False
        if dns_pontos and len(set(dns_lados)) > 1:
            iv = min(range(len(dns_pontos)), key=lambda i: dns_pontos[i])
            w = pontos[iv]
            for j in range(len(pontos)):
                if j == iv:
                    continue
                d = _desvio(pontos[j], p0, w)
                if d <= TOL_RETO or d >= 180.0 - TOL_RETO:
                    axial = True
        if len(dns_lados) > 1 and dns_pontos.count(max(dns_lados)) >= 2 and axial:
            peca = "joelho90_visita"
        elif len(dns_lados) > 1:
            peca = "te_reducao" if peca == "te" else "y_reducao"
        # Dois EXTREMOS que se encontram (nenhum ramal passa por ali) não são
        # derivação: é uma luva. Sem isto, o encontro virava uma «Y» sem
        # corpo — dois vizinhos, nenhum ramo.
        if not any(_grau_no_ponto.get((c, k), 0) >= 2 for c in cods):
            peca = "luva"
        encontros.append({"ramais": cods, "ponto": lista[0][2],
                          "dns": dns_pontos, "dns_lados": dns_lados,
                          "peca": peca, "vizinhos": pontos,
                          "sistema": sis_de.get(cods[0]) if cods else None})
        total[peca] = total.get(peca, 0) + n_deriv
        # A peça pertence ao ramal em que ela é a DERIVAÇÃO. Num encontro, esse é
        # o ramal que PASSA (segue por ali, grau 2+): é ele que ganha a
        # saída para o outro. O ramal que TERMINA ali é o que chega — e a
        # ligação dele é a ponta dele, não uma peça.
        #
        # Caso real (Aguateste.igz): o Ramal 1 passa por (0; 7,26; 3) e o
        # Ramal 2 termina nesse ponto. A derivação é do Ramal 1 («1 tê»),
        # como o projetista conta; o Ramal 2 conserva só as duas saídas
        # internas dele.
        dono = None
        for c in cods:
            if _grau_no_ponto.get((c, k), 0) >= 2:
                dono = c
                break
        if dono is None and cods:
            dono = cods[0]
        if dono is not None:
            por_ramal.setdefault(dono, {})
            por_ramal[dono][peca] = por_ramal[dono].get(peca, 0) + 1

    # (A redução por mudança de DN DENTRO de um ramal já é derivada acima: o DN
    # de cada nó vem do trecho que chega ali, e nós de grau 2 com bitolas
    # diferentes geram ``reducao``; em bifurcação, ``y_reducao``/``te_reducao``.)

    return {"pecas": total, "por_ramal": por_ramal, "detalhe": detalhe,
            "extremos": extremos, "encontros": encontros}


def pecas_do_documento(scene) -> dict:
    """Lê todos os ramais gravados no documento e deriva as peças deles.

    É o que o painel mostra e o que o orçamento lê: os dados vêm de
    ``group.ext[KEY]`` — nunca da malha. É por isso que o eixo foi gravado
    ao criar o ramal.
    """
    ramais = []
    try:
        grupos = list(scene.groups)
    except Exception:  # noqa: BLE001
        return derivar_pecas([])
    for g in grupos:
        ext = getattr(g, "ext", None)
        if not isinstance(ext, dict):
            continue
        d = ext.get(KEY)
        if not isinstance(d, dict):
            continue
        nos = d.get("nos")
        if not isinstance(nos, list) or len(nos) < 2:
            continue
        # ``derivar_pecas`` monta o grafo pelos TRECHOS ÚNICOS do percurso,
        # então basta passar a sequência de pontos. Documentos antigos, que
        # gravaram o percurso de ida-e-volta, são corrigidos do mesmo modo:
        # o comprimento dobrado e o grau falso desaparecem ao contar uma
        # vez só cada trecho.
        #
        # Os trechos vão junto (v4) para o DN de cada um valer: é o que faz
        # a redução aparecer quando a bitola muda no meio do ramal. Sem eles
        # (v2/v3), ``derivar_pecas`` aplica o DN do ramal a todos.
        ramais.append((d.get("ramal") or g.name,
                       d.get("sistema") or "?",
                       int(d.get("dn") or 0),
                       [tuple(p) for p in nos],
                       d.get("peca_bifurcacao") or "Y",
                       trechos_do_ramal(d)))
    return derivar_pecas(ramais)


#: A norma que manda em cada peça, para a linha do painel dizer de onde vem
#: o default. Não é bloqueante: é a razão da sugestão.
NORMA_DA_PECA = {
    "joelho90": "NBR 8160:1999 4.2.3.3 (ângulo ≤ 45° em horizontal)",
    "joelho90_visita": "NBR 8160 (joelho com visita)",
    "joelho90_bucha": "NBR 5648 (bucha de latão para aparelho)",
    "curva45": "NBR 8160:1999 4.2.3.3",
    "curva135": "NBR 8160:1999 4.2.3.3",
    "y": "NBR 8160:1999 (Y conduz o fluxo por gravidade)",
    "y_reducao": "NBR 8160:1999 + redução",
    "te": "NBR 8160:1999 (ventilação)",
    "te_reducao": "NBR 8160:1999 + redução",
    "te_rosca": "NBR 5688:2018 (rosca BSP de saída de água)",
    "reducao": "NBR 8160:1999 (mudança de bitola)",
}


def propor_juntas(scene, ignorar_inventario: bool = False) -> list:
    """As JUNTAS detectadas no documento, uma linha por nó.

    É a **proposta** da fatia 3: sai do eixo, é recalculada a cada leitura e
    não custa clique nenhum. Cada linha traz o default normativo e o DN dos
    dois lados — o que o painel precisa para a fila de resolução.

    A proposta **não** é o inventário. Ela só vira peça quando o usuário
    confirma (ou aceita o default), e é aí que a peça entra no orçamento.
    Assim a detecção continua automática e a decisão continua explícita.

    Devolve uma lista ordenada por nó::

        {"id": "J-01", "no": (x, y, z), "tipo": "joelho90",
         "dn": 25, "dn_jusante": 25, "angulo": 90.0,
         "ramais": ["Ramal 1"], "grau": 2, "bifurcacao": False,
         "origem": "auto", "norma": "...", "catalogo": None}
    """
    r = pecas_do_documento(scene)
    por_no: dict = {}
    ordem: list = []
    # Juntas já materializadas: não se propõe de novo. Em ``regenerar_pecas``
    # passa ``ignorar_inventario=True`` — as peças velhas vão sair e todas
    # as juntas têm de ser refeitas.
    feitos = set() if ignorar_inventario else {
        _chave(p["no"]) for _g, p in inventario_do_documento(scene)
        if p.get("no")}

    def nova(no, tipo, dn, dn_j, angulo, ramais, grau, bif,
             vizinhos=None, dns=None, sistema=None, prioridade=0):
        k = _chave(no)
        if k in feitos:
            return por_no.get(k)
        # Vizinhos DEDUPLICADOS (junto com o DN de cada um): dois ramais que
        # se tocam entregam o mesmo vizinho duas vezes, e isso degenerava a
        # peça (A == B, malha sem corpo).
        pares = list(dict.fromkeys(
            (tuple(v), int(d)) for v, d in zip(vizinhos or [], dns or [])))
        vizinhos = [p[0] for p in pares]
        dns = [p[1] for p in pares]
        if len(vizinhos) < 2:
            return None
        item = resolver(tipo, dn, dn_j, "soldavel", sistema)
        if k in por_no:
            # O ENCONTRO entre ramais manda sobre o detalhe interno do mesmo
            # nó: dois ramais que se tocam são uma derivação, não um joelho
            # de um deles. Sem isto, o tê de redução era engolido pelo
            # joelho que o ramal que passa tem ali.
            atual = por_no[k]
            if prioridade <= atual.get("_pri", 0):
                return atual
            atual.update({"tipo": tipo, "dn": dn, "dn_jusante": dn_j,
                          "angulo": angulo, "ramais": list(ramais),
                          "grau": grau, "bifurcacao": bif,
                          "vizinhos": vizinhos, "dns": dns,
                          "sistema": sistema, "fixacao": "soldavel",
                          "norma": NORMA_DA_PECA.get(tipo, ""),
                          "catalogo": item["codigo"] if item else None,
                          "_pri": prioridade})
            return atual
        por_no[k] = {"id": f"J-{len(ordem) + 1:02d}", "no": tuple(no),
                     "tipo": tipo, "dn": dn, "dn_jusante": dn_j,
                     "angulo": angulo, "ramais": list(ramais),
                     "grau": grau, "bifurcacao": bif,
                     "vizinhos": [tuple(v) for v in (vizinhos or [])],
                     "dns": list(dns or []),
                     "sistema": sistema,
                     "fixacao": "soldavel",
                     "origem": "auto",
                     "norma": NORMA_DA_PECA.get(tipo, ""),
                     "catalogo": item["codigo"] if item else None,
                     "_pri": prioridade}
        ordem.append(k)
        return por_no[k]

    for d in r.get("detalhe") or []:
        peca = d.get("peca")
        if not peca:
            continue
        lados = d.get("dn_lados") or [d.get("dn") or 0]
        dn_max = max(lados) if lados else 0
        dn_min = min(lados) if lados else 0
        nova(d["no"], peca, int(dn_max),
             int(dn_min) if dn_min != dn_max else None,
             float(d.get("angulo") or d.get("desvio") or 0.0),
             [d.get("ramal")], int(d.get("grau") or 2),
             bool(d.get("bifurcacao")),
             d.get("vizinhos"), d.get("dns"), d.get("sistema"))

    for e in r.get("encontros") or []:
        dns_enc = e.get("dns") or []
        dn_max = max(dns_enc) if dns_enc else 0
        dn_min = min(dns_enc) if dns_enc else 0
        nova(e["ponto"], e.get("peca") or "y",
             int(dn_max),
             int(dn_min) if dn_min != dn_max else None,
             90.0, e.get("ramais") or [], 3, True,
             e.get("vizinhos"), e.get("dns"), e.get("sistema"),
             prioridade=1)

    _aplicar_joelho_bucha(por_no, ordem, r)
    _aplicar_te_rosca(por_no, ordem, r)

    return [por_no[k] for k in ordem]


#: Comprimento do trecho terminal curto que pede BUCHA DE LATÃO (metros).
#: Numa instalação real, o joelho que recebe a torneira/chuveiro termina num
#: trecho de ~10 cm; ali vai o «joelho soldável com bucha de latão».
TRECHO_BUCHA = 0.10
#: Tolerância em torno dos 10 cm (metros).
TOL_BUCHA = 0.03
#: Quanto o tubo do lado da bucha recua — o trecho inteiro sai, e a torneira
#: entra direto na bucha.
RECUO_BUCHA = 0.10


def _aplicar_joelho_bucha(por_no, ordem, r) -> None:
    """Troca o joelho por «joelho soldável com bucha de latão» no terminal.

    Regra do projeto (só água fria e água quente): quando há um **joelho**
    e, de um dos lados, um **trecho curto de ~10 cm** terminando numa ponta
    livre, a peça passa a ser com BUCHA DE LATÃO, e a bucha fica do lado do
    trecho curto — é ali que a torneira, o chuveiro ou a ducha entram depois.

    ``r`` é o resultado de ``pecas_do_documento``: os extremos (grau 1) dão
    as pontas livres.
    """
    pontas = {_chave(e["ponto"]) for e in (r.get("extremos") or [])}
    for k, j in list(por_no.items()):
        if j.get("tipo") not in ("joelho90", "curva90"):
            continue
        if j.get("sistema") not in ("AF", "AQ"):
            continue
        no = j["no"]
        achou = None
        for v in (j.get("vizinhos") or []):
            d2 = ((v[0] - no[0]) ** 2 + (v[1] - no[1]) ** 2
                  + (v[2] - no[2]) ** 2) ** 0.5
            if abs(d2 - TRECHO_BUCHA) <= TOL_BUCHA and _chave(v) in pontas:
                achou = v
                break
        if achou is None:
            continue
        item = next((p for p in CATALOGO
                     if p.get("tipo") == "joelho90_bucha"
                     and j.get("dn") in (p.get("dn") or [])
                     and j.get("sistema") in (p.get("sistema") or [])), None)
        if item is None:
            continue
        j["tipo"] = "joelho90_bucha"
        j["catalogo"] = item["codigo"]
        j["fixacao"] = item.get("fixacao") or "soldavel"
        j["bucha_lado"] = list(achou)
        j["norma"] = NORMA_DA_PECA.get("joelho90_bucha", "")


def _aplicar_te_rosca(por_no, ordem, r) -> None:
    """Um TÊ cujo RAMO é um trecho curto (~10 cm) saindo a 90° vira «TÊ COM
    ROSCA»: é a saída de água (torneira, chuveiro, máquina).

    Só vale para água fria e água quente, e só quando o ramo é CURTO — se
    ele segue adiante no traçado, é uma derivação normal.
    """
    import math

    pontas = {_chave(e["ponto"]) for e in (r.get("extremos") or [])}
    for _k, j in list(por_no.items()):
        if j.get("tipo") not in ("te", "te_reducao"):
            continue
        if j.get("sistema") not in ("AF", "AQ"):
            continue
        no = j["no"]
        viz = j.get("vizinhos") or []
        if len(viz) < 3:
            continue
        # o ramo: o vizinho que NÃO é colinear com outro (o que sai a 90°)
        ramo = None
        for i, v in enumerate(viz):
            colinear = False
            for k2, w in enumerate(viz):
                if k2 == i:
                    continue
                ang = _desvio(tuple(v), tuple(no), tuple(w))
                if ang <= TOL_RETO or ang >= 180.0 - TOL_RETO:
                    colinear = True
                    break
            if not colinear:
                ramo = v
                break
        if ramo is None:
            continue
        comp = math.dist(tuple(ramo), tuple(no))
        if abs(comp - TRECHO_BUCHA) > TOL_BUCHA:
            continue
        if _chave(ramo) not in pontas:
            continue
        item = next((p for p in CATALOGO
                     if p.get("tipo") == "te_rosca"
                     and j.get("dn") in (p.get("dn") or [])
                     and j.get("sistema") in (p.get("sistema") or [])), None)
        if item is None:
            continue
        j["tipo"] = "te_rosca"
        j["catalogo"] = item["codigo"]
        j["fixacao"] = item.get("fixacao") or "soldavel_rosca"
        j["rosca"] = item.get("rosca")
        j["norma"] = NORMA_DA_PECA.get("te_rosca", "")


def _garantir_camada(scene, sis: str) -> str | None:
    """Devolve o nome da camada do sistema, criando-a se não existir.

    Uma camada por sistema é o que permite ligar/desligar só a agua fria,
    isolar o esgoto numa prancha, ou filtrar por camada no navegador — o
    mesmo padrão que o projeto AF.igz já usa («AF», «Esgoto», «PLUVIAL»).
    Camadas vivem na CENA (``scene.layers``), não no grupo; o grupo só
    carrega o nome, então a camada pode ser renomeada depois sem quebrar
    nada. Se a camada já existir (de um tubo anterior), reaproveita.
    """
    nome = camada_sistema(sis)
    try:
        existentes = {ly.name for ly in scene.layers}
    except Exception:  # noqa: BLE001 — host sem camadas
        return None
    if nome in existentes:
        return nome
    try:
        from core.layers import Layer
        scene.layers.append(Layer(nome))
        return nome
    except Exception:  # noqa: BLE001 — host sem o construtor esperado
        return None


# ---------------------------------------------------------------------------
# Geometria do eixo
# ---------------------------------------------------------------------------

def comprimento_eixo(nos) -> float:
    """O comprimento desenvolvido do eixo, em metros."""
    total = 0.0
    for a, b in zip(nos, nos[1:]):
        total += (QVector3D(*b) - QVector3D(*a)).length()
    return total


def _por_tubo(nos, sis: str, dn: int, trechos=None, cortes=None):
    """O tubo de parede fina que segue a polilinha.

    ``cortes`` — nó → quanto o tubo recua ali. ``_cortes_do_inventario``
    também devolve ``(nó, 'bucha')``: o lado da bucha do joelho, onde o
    trecho SOME (o aparelho entra direto na bucha).
    """
    from core.mesh import Mesh

    m = Mesh()
    cortes_bucha = set()
    if cortes:
        cortes_bucha = {k[0] for k in cortes
                        if isinstance(k, tuple) and len(k) == 2
                        and k[1] == "bucha"}
        cortes = {k: v for k, v in cortes.items()
                  if not (isinstance(k, tuple) and len(k) == 2
                          and k[1] == "bucha")}

    def _trecho_do(t, dn_padrao):
        a, b = _par(t)
        d = int(t.get("dn") or dn_padrao) if isinstance(t, dict) else dn_padrao
        if cortes:
            va, vb = QVector3D(*a), QVector3D(*b)
            v = vb - va
            L = v.length()
            if L > 1e-9:
                u = v / L
                ta = cortes.get(_chave(a))
                tb = cortes.get(_chave(b))
                # TREcho do lado da BUCHA: o tubo sai inteiro (vira vão).
                if (_chave(a) in cortes_bucha) or (_chave(b) in cortes_bucha):
                    return None
                fa = 1.0 if ta and ta >= L - 1e-6 else 0.45
                fb = 1.0 if tb and tb >= L - 1e-6 else 0.45
                if ta:
                    va = va + u * min(ta, L * fa)
                if tb:
                    vb = vb - u * min(tb, L * fb)
                a, b = (va.x(), va.y(), va.z()), (vb.x(), vb.y(), vb.z())
        return a, b, d

    if trechos:
        for t in trechos:
            res = _trecho_do(t, dn)
            if res is None:
                continue            # trecho do lado da bucha: não existe
            a, b, d = res
            pa, pb = QVector3D(*a), QVector3D(*b)
            r = (d / 2.0) / 1000.0
            esp = _esp_da_peca(d)
            casca = _casca_oca(pa, pb, r, esp, 16, ext=SOBREPOSICAO_TUBO)
            if casca:
                for f in casca:
                    m.add_face(list(reversed(f)))
                eixo = (pb - pa).normalized()
                comp = (pb - pa).length()
                _suavizar_trecho(m, eixo, comp, r)
                _suavizar_trecho(m, eixo, comp, r - esp)
        _suavizar_tudo(m)
        return m
    r = (dn / 2.0) / 1000.0
    esp = _esp_da_peca(dn)
    for a, b in zip(nos, nos[1:]):
        res = _trecho_do({"a": a, "b": b}, dn)
        if res is None:
            continue
        a, b, _d = res
        pa, pb = QVector3D(*a), QVector3D(*b)
        casca = _casca_oca(pa, pb, r, esp, 16, ext=SOBREPOSICAO_TUBO)
        if casca:
            for f in casca:
                m.add_face(list(reversed(f)))
            eixo = (pb - pa).normalized()
            comp = (pb - pa).length()
            _suavizar_trecho(m, eixo, comp, r)
            _suavizar_trecho(m, eixo, comp, r - esp)
    _suavizar_tudo(m)
    return m


def _frame_perp(d):
    """Um par (u, v) perpendicular a ``d`` e entre si."""
    aux = QVector3D(0, 0, 1) if abs(d.z()) < 0.9 else QVector3D(1, 0, 0)
    u = _un(QVector3D.crossProduct(d, aux))
    v = _un(QVector3D.crossProduct(d, u))
    return u, v


def _lado_dir(d, lado: int) -> QVector3D:
    """A direção da manopla: perpendicular ao eixo, girada ``lado``·90°."""
    import math

    u, v = _frame_perp(d)
    ang = (lado % 4) * math.pi / 2.0
    return _un(u * math.cos(ang) + v * math.sin(ang))


def _volante(centro, d, raio, esp, lados=24):
    """Um volante (manopla) simplificado: aro + cubo + três raios."""
    import math

    t = max(raio * 0.14, 0.004)
    faces = list(_casca_oca(centro - d * (t / 2), centro + d * (t / 2),
                            raio, esp, lados) or [])
    faces += list(_casca_oca(centro - d * (t * 1.2), centro + d * (t * 1.2),
                             raio * 0.3, esp, lados) or [])
    u, v = _frame_perp(d)
    # disco fino (fechado) em vez de raios: lê como volante e não intercepta
    disco = _casca_oca(centro - d * (t * 0.3), centro + d * (t * 0.3),
                       raio * 0.82, esp, lados)
    if disco:
        faces += disco
    return faces


def gerar_registro(tipo, no, direcao, dn, lado: int = 0, lados: int = 24,
                   acabamento: bool = False, fixacao: str = "soldavel"):
    """A malha de um REGISTRO (válvula) inline — com tudo suavizado."""
    m = _gerar_registro_bruto(tipo, no, direcao, dn, lado, lados,
                              acabamento, fixacao)
    try:
        _suavizar_tudo(m)
    except Exception:  # noqa: BLE001
        pass
    return m


def _gerar_registro_bruto(tipo, no, direcao, dn, lado: int = 0, lados: int = 24,
                          acabamento: bool = False,
                          fixacao: str = "soldavel"):
    """A malha de um REGISTRO (válvula) inline, procedural.

    ``tipo`` — ``pressao`` | ``esfera`` | ``gaveta``
    ``no``   — o ponto do eixo onde o registro entra
    ``direcao`` — vetor unitário do eixo naquele ponto
    ``lado`` — 0..3, o lado da manopla em passos de 90° ao redor do eixo

    O registro INTERROMPE a tubulação: o tubo recua meia peça de cada lado
    (ver ``_cortes_do_inventario``) e o corpo da válvula ocupa o vão. A
    manopla (volante ou alavanca) sai para o lado escolhido — é o que mostra
    o lado correto da instalação.
    """
    from core.mesh import Mesh

    m = Mesh()
    no = tuple(no)
    d = direcao if isinstance(direcao, QVector3D) else _un(QVector3D(*direcao))
    d = _un(d)
    if d.length() < 1e-9:
        return m
    dn = float(dn)
    rb = (dn / 2.0) / 1000.0 * FATOR_CORPO
    rs = (dn / 2.0) / 1000.0 * FATOR_SOQUETE
    esp = _esp_da_peca(dn)
    L = _comprimento_registro(tipo, dn)
    N = QVector3D(*no)
    A = N - d * (L / 2.0)
    B = N + d * (L / 2.0)
    lado_dir = _lado_dir(d, lado)

    def _add(faces, cor=None):
        for f in faces:
            face = m.add_face(list(reversed(f)))
            if cor is not None and face is not None:
                try:
                    face.attrs["color"] = cor
                except Exception:  # noqa: BLE001
                    pass

    corpo = _casca_oca(A, B, rb, esp, lados)
    if corpo:
        _add(corpo)
    for ponta, dentro in ((A, N), (B, N)):
        s = _soquete(ponta, dentro, rs, L * 0.22, esp, lados)
        if s:
            _add(s)
        if fixacao == "roscavel":
            # anéis de rosca na ponta
            for i in range(2):
                c0 = L * (0.04 + 0.08 * i)
                g = _casca_oca(ponta + (dentro - ponta).normalized() * c0,
                               ponta + (dentro - ponta).normalized() * (c0 + L * 0.05),
                               rs * 1.04, esp, lados)
                if g:
                    _add(g)
    if acabamento:
        # acabamento: um ressalto decorativo nas duas pontas do corpo
        for ponta in (A, B):
            g = _casca_oca(ponta, ponta + (N - ponta).normalized() * (L * 0.06),
                           rs * 1.02, esp, lados)
            if g:
                _add(g)

    if tipo == "gaveta":
        # corpo central mais alto + haste + volante VERMELHO (diferencia
        # do registro de pressão, que tem o volante na cor do corpo)
        h = _casca_oca(N - lado_dir * (rb * 0.2),
                       N + lado_dir * (L * 0.85), rb * 0.42, esp, lados)
        if h:
            _add(h)
        _add(_volante(N + lado_dir * (L * 0.95), lado_dir, rb * 1.5, esp, lados),
             cor=COR_VOLANTE_GAVETA)
    elif tipo == "esfera":
        # alavanca plana: um cabo que sai do corpo
        base = N + lado_dir * (rb * 0.75)
        ponta = base + lado_dir * (L * 0.55) + d * (L * 0.35)
        c = _casca_oca(base, ponta, rb * 0.14, rb * 0.07, 10)
        if c:
            _add(c)
        _add(_volante(base, lado_dir, rb * 0.42, esp, lados))
    elif tipo == "pressao":
        h = _casca_oca(N - lado_dir * (rb * 0.2),
                       N + lado_dir * (L * 0.6), rb * 0.38, esp, lados)
        if h:
            _add(h)
        _add(_volante(N + lado_dir * (L * 0.7), lado_dir, rb * 1.3, esp, lados))

    # Suavização a 50°: as longitudinais do corpo (eixo d) e as da
    # manopla (eixo lado_dir) ficam soft; os anéis ficam duros.
    _suavizar_trecho(m, d, L, rb, ANG_SUAVE_REGISTRO)
    _suavizar_trecho(m, d, L, rb - esp, ANG_SUAVE_REGISTRO)
    _suavizar_curto(m, d, rb, ANG_SUAVE_REGISTRO)
    if tipo in ("gaveta", "pressao", "esfera"):
        _suavizar_trecho(m, lado_dir, L, rb * 1.5, ANG_SUAVE_REGISTRO)
        _suavizar_curto(m, lado_dir, rb * 1.5, ANG_SUAVE_REGISTRO)
    return m


def gerar_luva_registro(tipo, no, direcao, dn, lados: int = 24):
    """A luva que acompanha o registro — com tudo suavizado."""
    m = _gerar_luva_bruta(tipo, no, direcao, dn, lados)
    try:
        _suavizar_tudo(m)
    except Exception:  # noqa: BLE001
        pass
    return m


def _gerar_luva_bruta(tipo, no, direcao, dn, lados: int = 24):
    """A luva que acompanha o registro (bucha de latão ou rosca).

    É uma luva curta: soquete de um lado, espiga/rosca do outro.
    """
    from core.mesh import Mesh

    m = Mesh()
    no = no if isinstance(no, QVector3D) else QVector3D(*no)
    d = direcao if isinstance(direcao, QVector3D) else _un(QVector3D(*direcao))
    d = _un(d)
    if d.length() < 1e-9:
        return m
    N = no
    dn = float(dn)
    rb = (dn / 2.0) / 1000.0 * FATOR_CORPO
    rs = (dn / 2.0) / 1000.0 * FATOR_SOQUETE
    esp = _esp_da_peca(dn)
    L = max(1.6 * dn / 1000.0, 0.03)
    A = N - d * (L / 2.0)
    B = N + d * (L / 2.0)

    def _add(faces):
        for f in faces:
            m.add_face(list(reversed(f)))

    c = _casca_oca(A, B, rb, esp, lados)
    if c:
        _add(c)
    s = _soquete(A, N, rs, L * 0.45, esp, lados)
    if s:
        _add(s)
    if tipo == "luva-soldavel-rosca":
        # espiga com anéis de rosca
        e = _casca_oca(B, N, rs * 0.95, esp, lados)
        if e:
            _add(e)
        for i in range(3):
            c0 = L * (0.55 + 0.12 * i)
            g = _casca_oca(N - d * (L * 0.1) + d * c0,
                           N - d * (L * 0.1) + d * (c0 + L * 0.06),
                           rs * 1.04, esp, lados)
            if g:
                _add(g)
    else:
        e = _casca_oca(B, N, rs * 0.95, esp, lados)
        if e:
            _add(e)
    _suavizar_trecho(m, d, L, rb, ANG_SUAVE_REGISTRO)
    _suavizar_trecho(m, d, L, rb - esp, ANG_SUAVE_REGISTRO)
    _suavizar_curto(m, d, rb, ANG_SUAVE_REGISTRO)
    return m


def _comprimento_registro(tipo, dn) -> float:
    """O comprimento do registro (e o vão que ele abre no tubo), em metros.

    Proporções medidas nos componentes de referência (DN25):
    pressão 8,5×8,8×10 cm; gaveta 4,5×5,4×7,5 cm; esfera 10×8,8×8,8 cm.
    """
    fator = {"pressao": 3.4, "gaveta": 3.0, "esfera": 4.0}.get(tipo, 4.0)
    return max(fator * dn / 1000.0, 0.05)


def _dir_key(v) -> tuple:
    """A chave de uma direção (vetor unitário arredondado)."""
    q = v if isinstance(v, QVector3D) else QVector3D(*v)
    u = _un(q)
    return (round(u.x(), 3), round(u.y(), 3), round(u.z(), 3))


def _ends_da_peca(tipo, no, vizinhos, dns) -> list:
    """Onde cada ponta da peça termina: ``[{"dir", "t"}]``.

    Simétrico: todos os lados recuam T — é o que mantém os cotovelos
    encostados. A EXCEÇÃO é o joelho com visita: o tubo MENOR avança
    mais 3,1 cm em direção à junção.
    """
    N = QVector3D(*no)
    T = _t_da_peca(dns, tipo)
    pts = list(dict.fromkeys(tuple(v) for v in vizinhos))
    iv = None
    if tipo == "joelho90_visita" and dns:
        iv = min(range(len(pts)), key=lambda i: dns[i] if i < len(dns) else 0)
    out = []
    for i, v in enumerate(pts):
        t = T - RECUO_VISITA if i == iv else T
        out.append({"dir": _dir_key(QVector3D(*v) - N), "t": t})
    return out


def _cortes_do_inventario(scene) -> dict:
    """Nó → quanto o tubo recua ali (peças e registros).

    No joelho COM BUCHA, o lado da bucha (o trecho curto) recua **até a
    boca da peça**: o pedaço de tubo que sobrava ali é eliminado — é ali
    que a torneira/chuveiro entra, não um tubo.
    """
    cortes: dict = {}
    for _g, p in inventario_do_documento(scene):
        no = p.get("no")
        if not no:
            continue
        cortes[_chave(no)] = _t_da_peca([p.get("dn") or 25], p.get("tipo"))
    # joelho com bucha: o lado da bucha recua o TRECHO INTEIRO (10 cm)
    for _g, p in inventario_do_documento(scene):
        if p.get("tipo") != "joelho90_bucha":
            continue
        lado = p.get("bucha_lado")
        if lado:
            cortes[( _chave(lado), "bucha")] = True
    # Registro: o tubo recua METADE do corpo de cada lado.
    try:
        grupos = list(scene.groups)
    except Exception:  # noqa: BLE001
        grupos = []

    def _anda(gs, prof=0):
        for g in gs:
            e = getattr(g, "ext", None)
            if isinstance(e, dict) and isinstance(e.get(KEY), dict):
                for r in (e[KEY].get("registros") or []):
                    no = r.get("no")
                    if not no:
                        continue
                    m = _comprimento_registro(
                        r.get("tipo"), r.get("dn") or 25) / 2.0
                    k = _chave(no)
                    cortes[k] = max(cortes.get(k, 0.0), m)
            if prof < 6:
                _anda(getattr(g, "children", None) or [], prof + 1)

    _anda(grupos)
    return cortes


def regerar_tubos(scene) -> int:
    """Refaz a malha dos ramais recuando o tubo nas peças materializadas.

    O EIXO não muda — ele é o dado. O que muda é a geometria, que passa a
    terminar na ponta de cada soquete em vez de atravessar a peça.
    """
    cortes = _cortes_do_inventario(scene)
    if not cortes:
        return 0
    n = 0
    for g in list(scene.groups):
        ext = getattr(g, "ext", None)
        if not isinstance(ext, dict):
            continue
        d = ext.get(KEY)
        if not isinstance(d, dict) or d.get("peca"):
            continue
        nos = d.get("nos")
        trechos = trechos_do_ramal(d)
        if not nos or not trechos:
            continue
        mesh = _por_tubo(nos, d.get("sistema") or "AF",
                         int(d.get("dn") or 0), trechos, cortes)
        if mesh.faces:
            g.mesh = mesh
            n += 1
    return n


def _suavizar_trecho(mesh, eixo, comp_trecho: float, raio: float,
                     ang_max: float = 30.0) -> int:
    """Marca como SUAVES as arestas LONGITUDINAIS de UMA casca.

    No IngeTrazo uma aresta ``soft`` fica no modelo mas não é desenhada, então
    a faceta grossa de 16 lados lê como superfície lisa em vez de um prisma
    canelado.

    Numa casca cilíndrica a distinção é GEOMÉTRICA, não de ângulo:

    - **longitudinal**: corre ao longo do tubo, comprimento = ``comp_trecho``;
    - **anel**: é a borda da ponta (ou a costura entre trechos), comprimento
      = a corda do polígono, ~``2*raio*sin(pi/lados)``.

    Filtrar só por ângulo erra em dois casos que apareceram de verdade: num
    tubo em L o eixo de um trecho não vale para o outro, e num tubo fino as
    arestas do ANEL ficam quase paralelas ao eixo (num DN25 a 5 mm de
    espessura o anel fecha 11° do eixo quando deveria ficar em 90°). Por isso
    exige os dois: dentro de 30° do eixo E comprimento mais próximo do
    trecho do que da corda do anel.

    Devolve quantas suavizou.
    """
    import math

    if mesh is None or comp_trecho <= 0 or raio <= 0:
        return 0
    cos_lim = math.cos(math.radians(ang_max))
    # A corda de um segmento do polígono de ``lados`` lados.
    corda = 2.0 * raio * math.sin(math.pi / 16.0)
    # Ponto de corte geométrico: cada aresta vai para o lado de quem estiver
    # mais perto, medido em razão logarítmica (é a comparação de comprimento).
    limiar = math.sqrt(comp_trecho * corda) if comp_trecho > corda else comp_trecho
    n_soft = 0
    for edge in list(mesh.edges):
        if getattr(edge, "soft", False):
            continue
        d = edge.b - edge.a
        comp = d.length()
        if comp < 1e-12:
            continue
        if abs(QVector3D.dotProduct(d.normalized(), eixo)) < cos_lim:
            continue                      # ângulo de anel: fica dura
        if comp < limiar:
            continue                      # comprimento de anel: fica dura
        edge.soft = True
        n_soft += 1
    return n_soft


def _suavizar_tudo(mesh) -> int:
    """Marca TODAS as arestas como suaves.

    No tubo, as arestas do anel (entre um trecho e o seguinte) também
    devem ficar suaves — é o que faz o tubo ler como cilindro contínuo.
    """
    n = 0
    for edge in list(mesh.edges):
        if getattr(edge, "soft", False):
            continue
        edge.soft = True
        n += 1
    return n


def _casca(pa: QVector3D, pb: QVector3D, raio: float, lados: int = 16):
    """Um cilindro aberto (casca) de ``pa`` a ``pb``, feito de quadrados.

    Devolve ``{"faces", "aneis"}``: as faces e, para cada quadrado, os quatro
    segmentos que o delimitam — para marcar como SUAVES as arestas que correm
    ao longo do tubo (as longitudinais) e deixar duras as que atravessam
    (entre um anel e o seguinte). Nas pontas fica o contrário: as
    longitudinais aparecem e o anel se suaviza, que é como o IngeTrazo evita
    o "costura" no bordo de um cilindro.
    """
    eixo = pb - pa
    L = eixo.length()
    if L < 1e-9 or raio <= 0:
        return None
    w = eixo / L
    # dois vetores perpendiculares a w
    aux = QVector3D(0, 0, 1) if abs(w.z()) < 0.9 else QVector3D(1, 0, 0)
    u = QVector3D.crossProduct(w, aux).normalized()
    v = QVector3D.crossProduct(w, u).normalized()

    import math

    anel_a, anel_b = [], []
    for i in range(lados):
        ang = 2.0 * math.pi * i / lados
        d = (u * math.cos(ang) + v * math.sin(ang)) * raio
        anel_a.append(pa + d)
        anel_b.append(pb + d)

    faces = []
    for i in range(lados):
        j = (i + 1) % lados
        # Ordem anti-horária vista de fora (normal para fora).
        faces.append([anel_a[i], anel_b[i], anel_b[j], anel_a[j]])
    return {"faces": faces, "aneis": (anel_a, anel_b)}


# ---------------------------------------------------------------------------
# Catálogo de peças
# ---------------------------------------------------------------------------

#: Cotas reais de catálogo (Tigre/Amanco), em mm: A = ponta a face,
#: D = diâmetro externo, R = raio da geratriz. Fonte: data/dimensoes_tigre.json.
DIMENSOES_TIGRE = {
    "curva_90": {
        "20": {"A": 49.5, "B": 28, "D": 20, "R": 40},
        "25": {"A": 78, "B": 34, "D": 25, "R": 64},
        "32": {"A": 86, "B": 43, "D": 32, "R": 64},
        "40": {"A": 106, "B": 52, "D": 40, "R": 92},
        "50": {"A": 131, "B": 63, "D": 50, "R": 112},
        "60": {"A": 156, "B": 78, "D": 60, "R": 120},
        "75": {"A": 210, "B": 85.5, "D": 75, "R": 112},
        "85": {"A": 237, "B": 97, "D": 85, "R": 127},
        "110": {"A": 306, "B": 125.5, "D": 110, "R": 131},
    },
    "curva_45": {
        "20": {"A": 50, "D": 20, "R": 35},
        "25": {"A": 60, "D": 25, "R": 50},
        "32": {"A": 68, "D": 32, "R": 60},
        "40": {"A": 88, "D": 40, "R": 70},
        "50": {"A": 95, "D": 50, "R": 80},
        "60": {"A": 105, "D": 60, "R": 100},
        "75": {"A": 135, "D": 75, "R": 130},
        "85": {"A": 155, "D": 85, "R": 150},
        "110": {"A": 215, "D": 110, "R": 200},
    },
    "joelho_90": {
        "20": {"A": 20, "D": 27},
        "25": {"A": 25, "D": 32},
        "32": {"A": 32, "D": 39},
        "40": {"A": 40, "D": 47},
        "50": {"A": 50, "D": 57},
        "60": {"A": 60, "D": 67},
        "75": {"A": 87.2, "D": 75},
        "85": {"A": 97.7, "D": 85},
        "110": {"A": 110, "D": 124},
    },
    "joelho_45": {
        "20": {"A": 22.3, "D": 20},
        "25": {"A": 25, "D": 24.5},
        "32": {"A": 32, "D": 29.5},
        "40": {"A": 40, "D": 35.5},
        "50": {"A": 50, "D": 42.5},
        "60": {"A": 60, "D": 49.5},
        "75": {"A": 75, "D": 60},
        "85": {"A": 85, "D": 67.5},
        "110": {"A": 110, "D": 85.5},
    },
    "luva_soldavel": {
        "20": {"A": 35, "D": 20},
        "25": {"A": 42, "D": 25},
        "32": {"A": 48, "D": 32},
        "40": {"A": 56, "D": 40},
    },
    "reducoes": {
        "te_reducao": {
            "25x20": {"A": 48, "B": 24, "D": 25, "d": 20},
            "32x20": {"A": 58, "B": 29, "D": 32, "d": 20},
            "32x25": {"A": 60, "B": 30, "D": 32, "d": 25},
            "40x25": {"A": 72, "B": 36, "D": 40, "d": 25},
            "40x32": {"A": 75, "B": 38, "D": 40, "d": 32},
            "50x25": {"A": 85, "B": 42, "D": 50, "d": 25},
            "50x32": {"A": 96, "B": 48, "D": 50, "d": 32},
            "50x40": {"A": 98, "B": 49, "D": 50, "d": 40},
            "60x32": {"A": 110, "B": 55, "D": 60, "d": 32},
            "60x40": {"A": 112, "B": 56, "D": 60, "d": 40},
            "60x50": {"A": 115, "B": 57, "D": 60, "d": 50},
        },
        "te_rosca": {            # A = ponta a ponta; B = braço sem rosca; C = braço com rosca;
            # D = diâmetro; R = rosca (BSP).
            "20x1/2": {"A": 55, "B": 26, "C": 40, "D": 20, "R": "1/2"},
            "25x1/2": {"A": 60, "B": 34, "C": 45.3, "D": 25, "R": "1/2"},
            "25x3/4": {"A": 66, "B": 34, "C": 45.8, "D": 25, "R": "3/4"},
            "32x3/4": {"A": 73, "B": 43, "C": 55.8, "D": 32, "R": "3/4"},
        },
        "luva_reducao": {
            "25x20": {"A": 40, "D": 25, "d": 20},
            "32x25": {"A": 46, "D": 32, "d": 25},
            "40x32": {"A": 54, "D": 40, "d": 32},
            "50x40": {"A": 62, "D": 50, "d": 40},
            "60x50": {"A": 72, "D": 60, "d": 50},
        },
        "bucha_reducao_soldavel": {
            "25x20": {"A": 20, "D": 25, "d": 20},
            "32x25": {"A": 23, "D": 32, "d": 25},
            "40x32": {"A": 26, "D": 40, "d": 32},
            "50x40": {"A": 30, "D": 50, "d": 40},
            "60x50": {"A": 35, "D": 60, "d": 50},
        },
    },
}

#: Catálogo gerado a partir das cotas reais (um item por tipo/bitola).
CATALOGO_TIGRE = [
    {"codigo": "curva90-20-sold", "tipo": "curva90", "angulo": 90, "dn": [20], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.47}},
    {"codigo": "curva90-25-sold", "tipo": "curva90", "angulo": 90, "dn": [25], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.2}},
    {"codigo": "curva90-32-sold", "tipo": "curva90", "angulo": 90, "dn": [32], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.18}},
    {"codigo": "curva90-40-sold", "tipo": "curva90", "angulo": 90, "dn": [40], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 6.26}},
    {"codigo": "curva90-50-sold", "tipo": "curva90", "angulo": 90, "dn": [50], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.57}},
    {"codigo": "curva90-60-sold", "tipo": "curva90", "angulo": 90, "dn": [60], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.84}},
    {"codigo": "curva90-75-sold", "tipo": "curva90", "angulo": 90, "dn": [75], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 10.69}},
    {"codigo": "curva90-85-sold", "tipo": "curva90", "angulo": 90, "dn": [85], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 11.89}},
    {"codigo": "curva90-110-sold", "tipo": "curva90", "angulo": 90, "dn": [110], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 14.8}},
    {"codigo": "curva45-20-sold", "tipo": "curva45", "angulo": 45, "dn": [20], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 2.56}},
    {"codigo": "curva45-25-sold", "tipo": "curva45", "angulo": 45, "dn": [25], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.1}},
    {"codigo": "curva45-32-sold", "tipo": "curva45", "angulo": 45, "dn": [32], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.82}},
    {"codigo": "curva45-40-sold", "tipo": "curva45", "angulo": 45, "dn": [40], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.62}},
    {"codigo": "curva45-50-sold", "tipo": "curva45", "angulo": 45, "dn": [50], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.59}},
    {"codigo": "curva45-60-sold", "tipo": "curva45", "angulo": 45, "dn": [60], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 6.52}},
    {"codigo": "curva45-75-sold", "tipo": "curva45", "angulo": 45, "dn": [75], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.89}},
    {"codigo": "curva45-85-sold", "tipo": "curva45", "angulo": 45, "dn": [85], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.77}},
    {"codigo": "curva45-110-sold", "tipo": "curva45", "angulo": 45, "dn": [110], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 10.92}},
    {"codigo": "joelho90-20-sold", "tipo": "joelho90", "angulo": 90, "dn": [20], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 2.85}},
    {"codigo": "joelho90-25-sold", "tipo": "joelho90", "angulo": 90, "dn": [25], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.45}},
    {"codigo": "joelho90-32-sold", "tipo": "joelho90", "angulo": 90, "dn": [32], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.26}},
    {"codigo": "joelho90-40-sold", "tipo": "joelho90", "angulo": 90, "dn": [40], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.14}},
    {"codigo": "joelho90-50-sold", "tipo": "joelho90", "angulo": 90, "dn": [50], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 6.22}},
    {"codigo": "joelho90-60-sold", "tipo": "joelho90", "angulo": 90, "dn": [60], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.26}},
    {"codigo": "joelho90-75-sold", "tipo": "joelho90", "angulo": 90, "dn": [75], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.78}},
    {"codigo": "joelho90-85-sold", "tipo": "joelho90", "angulo": 90, "dn": [85], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 9.76}},
    {"codigo": "joelho90-110-sold", "tipo": "joelho90", "angulo": 90, "dn": [110], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 12.15}},
    {"codigo": "joelho45-20-sold", "tipo": "joelho45", "angulo": 45, "dn": [20], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 2.73}},
    {"codigo": "joelho45-25-sold", "tipo": "joelho45", "angulo": 45, "dn": [25], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.3}},
    {"codigo": "joelho45-32-sold", "tipo": "joelho45", "angulo": 45, "dn": [32], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.07}},
    {"codigo": "joelho45-40-sold", "tipo": "joelho45", "angulo": 45, "dn": [40], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.92}},
    {"codigo": "joelho45-50-sold", "tipo": "joelho45", "angulo": 45, "dn": [50], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.95}},
    {"codigo": "joelho45-60-sold", "tipo": "joelho45", "angulo": 45, "dn": [60], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 6.95}},
    {"codigo": "joelho45-75-sold", "tipo": "joelho45", "angulo": 45, "dn": [75], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.4}},
    {"codigo": "joelho45-85-sold", "tipo": "joelho45", "angulo": 45, "dn": [85], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 9.34}},
    {"codigo": "joelho45-110-sold", "tipo": "joelho45", "angulo": 45, "dn": [110], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 11.63}},
    {"codigo": "luva-20-sold", "tipo": "luva", "angulo": 0, "dn": [20], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 2.15}},
    {"codigo": "luva-25-sold", "tipo": "luva", "angulo": 0, "dn": [25], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 2.6}},
    {"codigo": "luva-32-sold", "tipo": "luva", "angulo": 0, "dn": [32], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.21}},
    {"codigo": "luva-40-sold", "tipo": "luva", "angulo": 0, "dn": [40], "dn_j": None, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 5688:2018", "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.88}},
    {"codigo": "te_reducao-25x20-sold", "tipo": "te_reducao", "angulo": 90, "dn": [25], "dn_j": 20, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.0}},
    {"codigo": "te_reducao-32x20-sold", "tipo": "te_reducao", "angulo": 90, "dn": [32], "dn_j": 20, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.93}},
    {"codigo": "te_reducao-32x25-sold", "tipo": "te_reducao", "angulo": 90, "dn": [32], "dn_j": 25, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.93}},
    {"codigo": "te_reducao-40x25-sold", "tipo": "te_reducao", "angulo": 90, "dn": [40], "dn_j": 25, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.96}},
    {"codigo": "te_reducao-40x32-sold", "tipo": "te_reducao", "angulo": 90, "dn": [40], "dn_j": 32, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.96}},
    {"codigo": "te_reducao-50x25-sold", "tipo": "te_reducao", "angulo": 90, "dn": [50], "dn_j": 25, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.21}},
    {"codigo": "te_reducao-50x32-sold", "tipo": "te_reducao", "angulo": 90, "dn": [50], "dn_j": 32, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.21}},
    {"codigo": "te_reducao-50x40-sold", "tipo": "te_reducao", "angulo": 90, "dn": [50], "dn_j": 40, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.21}},
    {"codigo": "te_reducao-60x32-sold", "tipo": "te_reducao", "angulo": 90, "dn": [60], "dn_j": 32, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.42}},
    {"codigo": "te_reducao-60x40-sold", "tipo": "te_reducao", "angulo": 90, "dn": [60], "dn_j": 40, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.42}},
    {"codigo": "te_reducao-60x50-sold", "tipo": "te_reducao", "angulo": 90, "dn": [60], "dn_j": 50, "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'], "norma": "NBR 8160:1999", "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.42}},
    # ---------------------------------------------------------
    # REDUÇÕES — duas peças DIFERENTES, e o catálogo trazia as
    # duas com o mesmo preço (erro). Bucha encaixa dentro da bolsa
    # de outra conexão; luva une dois tubos, com bolsa nas duas
    # pontas. Preços: média da faixa de mercado informada pelo
    # usuário em 12/2026 — ESTIMATIVA, marca «a confirmar».
    # ---------------------------------------------------------
    {"codigo": "luva_reducao-25x20-sold", "tipo": "luva_reducao", "angulo": 0.0,
     "dn": [25], "dn_j": 20,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 2.20}},
    {"codigo": "luva_reducao-32x25-sold", "tipo": "luva_reducao", "angulo": 0.0,
     "dn": [32], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 3.75}},
    {"codigo": "luva_reducao-40x32-sold", "tipo": "luva_reducao", "angulo": 0.0,
     "dn": [40], "dn_j": 32,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 7.00}},
    {"codigo": "luva_reducao-50x25-sold", "tipo": "luva_reducao", "angulo": 0.0,
     "dn": [50], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 9.25}},
    {"codigo": "luva_reducao-50x32-sold", "tipo": "luva_reducao", "angulo": 0.0,
     "dn": [50], "dn_j": 32,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 10.00}},
    {"codigo": "luva_reducao-50x40-sold", "tipo": "luva_reducao", "angulo": 0.0,
     "dn": [50], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 11.00}},
    {"codigo": "luva_reducao-60x50-sold", "tipo": "luva_reducao", "angulo": 0.0,
     "dn": [60], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 20.00}},
    {"codigo": "bucha_reducao-25x20-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [25], "dn_j": 20,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 1.30}},
    {"codigo": "bucha_reducao-32x20-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [32], "dn_j": 20,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 3.35}},
    {"codigo": "bucha_reducao-32x25-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [32], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 2.15}},
    {"codigo": "bucha_reducao-40x25-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [40], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 6.75}},
    {"codigo": "bucha_reducao-40x32-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [40], "dn_j": 32,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 5.40}},
    {"codigo": "bucha_reducao-50x25-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [50], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 7.50}},
    {"codigo": "bucha_reducao-50x32-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [50], "dn_j": 32,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 8.50}},
    {"codigo": "bucha_reducao-50x40-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [50], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 7.90}},
    {"codigo": "bucha_reducao-60x50-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [60], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 15.30}},
    {"codigo": "bucha_reducao-75x50-sold", "tipo": "bucha_reducao", "angulo": 0.0,
     "dn": [75], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['AF', 'AQ'],
     "norma": "NBR 5648",
     "preco": {"origem": "a confirmar", "valor": 34.00}},
    {"codigo": "reducao-excentrica-50x40-sold", "tipo": "reducao", "angulo": 0.0,
     "dn": [50], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'],
     "norma": "NBR 8160:1999",
     "excentrica": True,
     "preco": {"origem": "a confirmar", "valor": 7.00}},
    {"codigo": "reducao-excentrica-75x50-sold", "tipo": "reducao", "angulo": 0.0,
     "dn": [75], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'],
     "norma": "NBR 8160:1999",
     "excentrica": True,
     "preco": {"origem": "a confirmar", "valor": 9.50}},
    {"codigo": "reducao-excentrica-100x50-sold", "tipo": "reducao", "angulo": 0.0,
     "dn": [100], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'],
     "norma": "NBR 8160:1999",
     "excentrica": True,
     "preco": {"origem": "a confirmar", "valor": 9.25}},
    {"codigo": "reducao-excentrica-100x75-sold", "tipo": "reducao", "angulo": 0.0,
     "dn": [100], "dn_j": 75,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'],
     "norma": "NBR 8160:1999",
     "excentrica": True,
     "preco": {"origem": "a confirmar", "valor": 10.75}},
    {"codigo": "reducao-excentrica-150x100-sold", "tipo": "reducao", "angulo": 0.0,
     "dn": [150], "dn_j": 100,
     "fixacao": "soldavel", "material": "pvc", "sistema": ['EG', 'PL'],
     "norma": "NBR 8160:1999",
     "excentrica": True,
     "preco": {"origem": "a confirmar", "valor": 41.50}},
]

#: Esgoto também usa DN 40/50/60 (a série começa em 40): os itens pequenos
#: do catálogo gerado valem para água fria/quente E esgoto.
for _p in CATALOGO_TIGRE:
    if 40 <= _p["dn"][0] <= 60 and "EG" not in _p["sistema"]:
        _p["sistema"] = ["AF", "AQ", "EG"]

#: O catálogo comercial. Cada peça é um registro de DADO, não de código:
#: acrescentar uma linha nova não muda o gerador. ``dn`` é a lista de bitolas
#: em que a peça existe de verdade — é o que impede inserir «joelho 90°
#: DN150 soldável» se ele não existir na linha.
#:
#: ``preco.origem`` é obrigatório: item sem lastro leva ``"NC"`` e o valor é
#: estimativa. Nunca somar composição com item que ela já contém.
CATALOGO = CATALOGO_TIGRE + [
    {"codigo": "curva135-50-sold", "tipo": "curva135", "angulo": 135.0,
     "dn": [20, 25, 32, 40, 50, 60, 75, 100], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc",
     "sistema": ["AF", "AQ", "EG", "PL"],
     "norma": "NBR 8160:1999", "preco": {"origem": "cotação 12/2026", "valor": 15.50}},
    {"codigo": "y-reducao-50x25-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [50], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999", "preco": {"origem": "cotação 12/2026", "valor": 16.50}},
    {"codigo": "joelho90-visita-50x25-sold", "tipo": "joelho90_visita",
     "angulo": 90.0, "dn": [50], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999", "preco": {"origem": "cotação 12/2026", "valor": 22.00}},
    # Joelho soldável COM BUCHA DE LATÃO: a bucha (fêmea) recebe a torneira,
    # o chuveiro ou a ducha. É a peça do terminal — o trecho curto de ~10 cm
    # que sai do joelho para o aparelho.
    {"codigo": "joelho90-bucha-20-sold", "tipo": "joelho90_bucha",
     "angulo": 90.0, "dn": [20], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc+latão", "sistema": ["AF", "AQ"],
     "norma": "NBR 5648", "preco": {"origem": "SINAPI SP Out/2026", "valor": 9.80}},
    {"codigo": "joelho90-bucha-25-sold", "tipo": "joelho90_bucha",
     "angulo": 90.0, "dn": [25], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc+latão", "sistema": ["AF", "AQ"],
     "norma": "NBR 5648", "preco": {"origem": "SINAPI SP Out/2026", "valor": 11.40}},
    {"codigo": "joelho90-bucha-32-sold", "tipo": "joelho90_bucha",
     "angulo": 90.0, "dn": [32], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc+latão", "sistema": ["AF", "AQ"],
     "norma": "NBR 5648", "preco": {"origem": "SINAPI SP Out/2026", "valor": 14.20}},
    {"codigo": "joelho90-bucha-40-sold", "tipo": "joelho90_bucha",
     "angulo": 90.0, "dn": [40], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc+latão", "sistema": ["AF", "AQ"],
     "norma": "NBR 5648", "preco": {"origem": "SINAPI SP Out/2026", "valor": 17.60}},
    {"codigo": "joelho90-bucha-50-sold", "tipo": "joelho90_bucha",
     "angulo": 90.0, "dn": [50], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc+latão", "sistema": ["AF", "AQ"],
     "norma": "NBR 5648", "preco": {"origem": "cotação 12/2026", "valor": 26.00}},
    # Esgoto também usa DN 40/50/60: normaliza o sistema dos itens pequenos.
    {"codigo": "te-reducao-100x50-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [100], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 23.50}},
    # 100 x 40: a ligação de um ramal DN40 (lavatório, bidê, tanque) num
    # coletor DN100. A NBR 8160 permite a entrada com redução desde que o
    # diâmetro do ramal não seja maior que a metade do coletor: 40 ≤ 100/2.
    {"codigo": "te-reducao-100x40-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [100], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 23.50}},
    {"codigo": "y-reducao-150x40-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [150], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 98.00}},
    # Tê e Y de esgoto nas bitolas que faltavam (a série de esgoto tem 40…150).
    {"codigo": "te-40-sold", "tipo": "te", "angulo": 90.0,
     "dn": [40], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 6.80}},
    {"codigo": "te-50-sold", "tipo": "te", "angulo": 90.0,
     "dn": [50], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.40}},
    {"codigo": "te-75-sold", "tipo": "te", "angulo": 90.0,
     "dn": [75], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 13.20}},
    {"codigo": "te-150-sold", "tipo": "te", "angulo": 90.0,
     "dn": [150], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 68.50}},
    {"codigo": "y-40-sold", "tipo": "y", "angulo": 45.0,
     "dn": [40], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.90}},
    {"codigo": "y-50-sold", "tipo": "y", "angulo": 45.0,
     "dn": [50], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 9.60}},
    {"codigo": "y-75-sold", "tipo": "y", "angulo": 45.0,
     "dn": [75], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 15.40}},
    {"codigo": "y-150-sold", "tipo": "y", "angulo": 45.0,
     "dn": [150], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 115.00}},
    # Y de redução de esgoto que faltavam.
    {"codigo": "y-reducao-100x40-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [100], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 26.50}},
    {"codigo": "y-reducao-100x50-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [100], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 24.50}},
    {"codigo": "y-reducao-150x100-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [150], "dn_j": 100,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 88.50}},
    # Joelho 90° COM VISITA (inspeção): cotovelo com um ramal curto para
    # a visita, usado em esgoto onde há mudança de direção com redução.
    {"codigo": "joelho90-visita-100x50-sold", "tipo": "joelho90_visita", "angulo": 90.0,
     "dn": [100], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 32.50}},
    {"codigo": "joelho90-visita-100x40-sold", "tipo": "joelho90_visita", "angulo": 90.0,
     "dn": [100], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 32.50}},
    {"codigo": "joelho90-visita-150x100-sold", "tipo": "joelho90_visita", "angulo": 90.0,
     "dn": [150], "dn_j": 100,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 74.00}},
    # Reduções que faltavam na biblioteca (tê e Y, esgoto).
    {"codigo": "te-reducao-150x100-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [150], "dn_j": 100,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 68.50}},
    {"codigo": "te-reducao-150x75-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [150], "dn_j": 75,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 72.00}},
    {"codigo": "te-reducao-100x75-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [100], "dn_j": 75,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 28.00}},
    {"codigo": "te-reducao-75x50-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [75], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 18.50}},
    {"codigo": "te-reducao-75x40-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [75], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 18.50}},
    {"codigo": "te-reducao-50x40-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [50], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 11.50}},
    {"codigo": "y-reducao-150x75-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [150], "dn_j": 75,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 92.00}},
    {"codigo": "y-reducao-150x50-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [150], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 95.00}},
    {"codigo": "y-reducao-100x32-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [100], "dn_j": 32,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 31.00}},
    {"codigo": "y-reducao-75x50-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [75], "dn_j": 50,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 22.00}},
    {"codigo": "y-reducao-75x40-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [75], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 22.00}},
    {"codigo": "y-reducao-50x40-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [50], "dn_j": 40,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "cotação 12/2026", "valor": 14.50}},
    {"codigo": "joelho90-25-sold", "tipo": "joelho90", "angulo": 90.0,
     "dn": [20, 25, 32, 40, 50, 60], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.45}},
    {"codigo": "curva45-25-sold", "tipo": "curva45", "angulo": 45.0,
     "dn": [20, 25, 32, 40, 50, 60], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.10}},
    {"codigo": "y-100x75-sold", "tipo": "y", "angulo": 45.0,
     "dn": [100], "dn_j": 75,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 18.90}},
    {"codigo": "te-100-sold", "tipo": "te", "angulo": 90.0,
     "dn": [100], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 16.40}},
    {"codigo": "te-25-sold", "tipo": "te", "angulo": 90.0,
     "dn": [20, 25, 32, 40, 50, 60, 75], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.10}},
    {"codigo": "joelho90-100-sold", "tipo": "joelho90", "angulo": 90.0,
     "dn": [75, 100, 150], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 21.70}},
    {"codigo": "curva45-100-sold", "tipo": "curva45", "angulo": 45.0,
     "dn": [75, 100, 150], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 19.40}},
    {"codigo": "y-100x100-sold", "tipo": "y", "angulo": 45.0,
     "dn": [100], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 24.80}},
    {"codigo": "curva90-25-sold", "tipo": "curva90", "angulo": 90.0,
     "dn": [20, 25, 32, 40, 50, 60], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.20}},
    {"codigo": "joelho45-25-sold", "tipo": "joelho45", "angulo": 45.0,
     "dn": [20, 25, 32, 40, 50, 60], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 3.30}},
    {"codigo": "luva-25-sold", "tipo": "luva", "angulo": 0.0,
     "dn": [20, 25, 32, 40, 50, 60], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 2.60}},
    {"codigo": "curva90-100-sold", "tipo": "curva90", "angulo": 90.0,
     "dn": [75, 100, 150], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 26.50}},
    {"codigo": "joelho45-100-sold", "tipo": "joelho45", "angulo": 45.0,
     "dn": [75, 100, 150], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 22.30}},
    {"codigo": "luva-100-sold", "tipo": "luva", "angulo": 0.0,
     "dn": [75, 100, 150], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 15.70}},
    {"codigo": "te-reducao-25x20-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [25], "dn_j": 20,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 4.80}},
    {"codigo": "te-reducao-32x25-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [32], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.40}},
    {"codigo": "te-reducao-40x25-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [40], "dn_j": 25,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 6.20}},
    {"codigo": "te-reducao-100x75-sold", "tipo": "te_reducao", "angulo": 90.0,
     "dn": [100], "dn_j": 75,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 19.80}},
    {"codigo": "y-reducao-100x75-sold", "tipo": "y_reducao", "angulo": 45.0,
     "dn": [100], "dn_j": 75,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 27.40}},
    {"codigo": "joelho90-25-rosca", "tipo": "joelho90", "angulo": 90.0,
     "dn": [20, 25, 32, 40, 50], "dn_j": None,
     "fixacao": "soldavel_rosca", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 5.80}},
    {"codigo": "joelho90-100-rosca", "tipo": "joelho90", "angulo": 90.0,
     "dn": [75, 100], "dn_j": None,
     "fixacao": "soldavel_rosca", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 29.90}},
    # TÊ COM ROSCA: os dois lados soldáveis (passa reto) e o RAMO com rosca
    # BSP — é a peça da saída de água (torneira, chuveiro, máquina). Cotas da
    # tabela do fabricante (A/B/C/D/R), em mm.
    {"codigo": "te-rosca-20x1/2", "tipo": "te_rosca", "angulo": 90.0,
     "dn": [20], "dn_j": None, "rosca": "1/2",
     "fixacao": "soldavel_rosca", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 12.40}},
    {"codigo": "te-rosca-25x1/2", "tipo": "te_rosca", "angulo": 90.0,
     "dn": [25], "dn_j": None, "rosca": "1/2",
     "fixacao": "soldavel_rosca", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 14.80}},
    {"codigo": "te-rosca-25x3/4", "tipo": "te_rosca", "angulo": 90.0,
     "dn": [25], "dn_j": None, "rosca": "3/4",
     "fixacao": "soldavel_rosca", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 16.20}},
    {"codigo": "te-rosca-32x3/4", "tipo": "te_rosca", "angulo": 90.0,
     "dn": [32], "dn_j": None, "rosca": "3/4",
     "fixacao": "soldavel_rosca", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 19.60}},
    # CURVA DE TRANSPOSIÇÃO (o «pulo»): peça de LINHA utilizada, não é
    # conexão detectada por ângulo — insere-se no eixo como o registro.
    {"codigo": "curva-transposicao-20-sold", "tipo": "transposicao",
     "angulo": 0.0, "dn": [20], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 18.60}},
    {"codigo": "curva-transposicao-25-sold", "tipo": "transposicao",
     "angulo": 0.0, "dn": [25], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 24.90}},
    {"codigo": "curva-transposicao-32-sold", "tipo": "transposicao",
     "angulo": 0.0, "dn": [32], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 33.40}},
    {"codigo": "luva-soldavel-bucha", "tipo": "luva_registro", "angulo": 0.0,
     "dn": [20, 25, 32, 40, 50, 60], "dn_j": None,
     "fixacao": "soldavel", "material": "latão", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 8.90}},
    {"codigo": "luva-soldavel-rosca", "tipo": "luva_registro", "angulo": 0.0,
     "dn": [20, 25, 32, 40, 50], "dn_j": None,
     "fixacao": "roscavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.60}},
    {"codigo": "cruzeta-25-sold", "tipo": "cruzeta", "angulo": 90.0,
     "dn": [20, 25, 32, 40], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 7.90}},
    {"codigo": "cruzeta-100-sold", "tipo": "cruzeta", "angulo": 90.0,
     "dn": [100], "dn_j": None,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["EG", "PL"],
     "norma": "NBR 8160:1999",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 34.50}},
    {"codigo": "reducao-25x20-sold", "tipo": "reducao", "angulo": 0.0,
     "dn": [25], "dn_j": 20,
     "fixacao": "soldavel", "material": "pvc", "sistema": ["AF", "AQ"],
     "norma": "NBR 5688:2018",
     "preco": {"origem": "SINAPI SP Out/2026", "valor": 2.20}},
]

#: Nome de exibição das fixações.
FIXACOES = {"soldavel": "Soldável", "roscavel": "Rosqueável",
            "soldavel_rosca": "Soldável + rosca", "embutir": "Embutir"}


def resolver(tipo, dn, dn_j=None, fixacao="soldavel", sistema=None,
             catalogo=None) -> dict | None:
    """A peça do catálogo que serve para ``tipo``/``dn``, ou ``None``.

    A busca é por bitola REAL: se o catálogo não tem a peça naquela bitola,
    devolve ``None`` — e o painel oferece as alternativas em vez de inserir
    algo que não existe. É a validação «comercialmente disponível».
    """
    itens = CATALOGO if catalogo is None else catalogo
    candidatos = [p for p in itens if p.get("tipo") == tipo]
    if sistema:
        filtrados = [p for p in candidatos if sistema in (p.get("sistema") or [])]
        candidatos = filtrados or candidatos
    iguais = [p for p in candidatos
              if dn in (p.get("dn") or [])
              and (dn_j is None or p.get("dn_j") in (None, dn_j))]
    if iguais:
        fix = [p for p in iguais if p.get("fixacao") == fixacao]
        return (fix or iguais)[0]
    return None


def alternativas(tipo, dn, dn_j=None, catalogo=None) -> list:
    """As bitolas em que a peça existe, para o painel oferecer."""
    itens = CATALOGO if catalogo is None else catalogo
    saida = []
    for p in itens:
        if p.get("tipo") != tipo:
            continue
        for d in p.get("dn") or []:
            saida.append(f"{p['codigo']} (DN{d}"
                         + (f"×{p['dn_j']}" if p.get("dn_j") else "") + ")")
    return sorted(set(saida))


# ---------------------------------------------------------------------------
# Geometria procedural das peças
# ---------------------------------------------------------------------------

def _un(v):
    """O vetor unitário de ``v`` (QVector3D)."""
    n = v.length()
    return v / n if n > 1e-12 else QVector3D(0, 0, 0)


def _cone(pa: QVector3D, pb: QVector3D, ra: float, rb: float,
          lados: int = 16):
    """Um cone/casca cônica de ``pa`` (raio ``ra``) a ``pb`` (raio ``rb``).

    É a redução: a peça que nasce quando a bitola muda no meio do ramal.
    """
    import math

    eixo = pb - pa
    L = eixo.length()
    if L < 1e-9 or ra <= 0 or rb <= 0:
        return None
    w = eixo / L
    aux = QVector3D(0, 0, 1) if abs(w.z()) < 0.9 else QVector3D(1, 0, 0)
    u = _un(QVector3D.crossProduct(w, aux))
    v = _un(QVector3D.crossProduct(w, u))
    anel_a, anel_b = [], []
    for i in range(lados):
        ang = 2.0 * math.pi * i / lados
        d = u * math.cos(ang) + v * math.sin(ang)
        anel_a.append(pa + d * ra)
        anel_b.append(pb + d * rb)
    faces = []
    for i in range(lados):
        j = (i + 1) % lados
        faces.append([anel_a[i], anel_b[i], anel_b[j], anel_a[j]])
    return {"faces": faces, "aneis": (anel_a, anel_b)}


#: Fatores da geometria da PEÇA (não do tubo). A peça é mais encorpada que o
#: tubo e tem um SOQUETE alargado na ponta — é o que faz ela ler como peça de
#: verdade, e não como um tubo dobrado.
#: REDUCAO_EG — (DN maior, DN menor, cota A, ...) em mm.
REDUCAO_EG = {
    (50, 40, 77.0, 26.0, 30.0),
    (75, 50, 108.5, 39.0, 52.0),
    (100, 50, 130.5, 39.0, 59.0),
    (100, 75, 122.0, 44.0, 59.0),
    (150, 100, 148.9, 50.0, 67.0),
    (200, 150, 163.5, 60.0, 77.0),
}

#: BUCHA_AF — (DN maior, DN menor, cota A, ...) em mm.
BUCHA_AF = {
    (25, 20, 18.5, 14.5, True),
    (32, 20, 44.0, 14.5, False),
    (32, 25, 22.0, 17.5, True),
    (40, 25, 51.8, 17.5, False),
    (40, 32, 26.0, 21.5, True),
    (50, 25, 61.0, 17.5, False),
    (50, 32, 61.3, 21.5, False),
    (50, 40, 31.0, 26.0, True),
    (60, 50, 71.8, 31.0, False),
    (75, 50, 85.5, 31.0, False),
}

#: LUVA_AF — (DN maior, DN menor, cota A, ...) em mm.
LUVA_AF = {
    (25, 20, 41.0, 17.5, 14.5),
    (32, 25, 53.0, 21.5, 17.5),
    (40, 32, 68.0, 26.0, 21.5),
    (50, 25, 65.0, 31.0, 17.5),
    (50, 32, 70.0, 31.0, 21.5),
    (50, 40, 72.0, 31.0, 26.0),
    (60, 50, 72.5, 35.5, 31.0),
    # ESGOTO (série normal, branco). A tabela do fabricante dá, nesta
    # família, a bolsa MAIOR antes da menor — por isso a ordem aqui é
    # (A, maior, menor), e a função de baixo confere qual é qual pelo
    # tamanho, em vez de confiar na posição.
    (75, 50, 108.5, 52.0, 39.0),
    (100, 50, 130.5, 59.0, 39.0),
    (100, 75, 122.0, 59.0, 44.0),
    (150, 100, 148.9, 67.0, 50.0),
}


def comprimento_da_reducao(dns, tipo: str = "reducao") -> float:
    """O comprimento REAL da peça (cota A), em metros.

    Vem da tabela do fabricante; sem ela, cai no valor por fórmula. É o
    que faz o tubo recuar o quanto deve: com o comprimento certo, a peça
    encaixa sem deixar folga nem invadir o vizinho.
    """
    try:
        D = max(dns)
        d = min(dns)
    except Exception:  # noqa: BLE001
        return 0.0
    tabela = {"reducao": REDUCAO_EG, "bucha_reducao": BUCHA_AF,
              "luva_reducao": LUVA_AF,
              "luva": LUVA_AF}.get(tipo) or []
    for it in tabela:
        if it[0] == D and it[1] == d:
            return it[2] / 1000.0
    return 0.0


def bolsas_da_reducao(dns, tipo: str = "reducao") -> tuple:
    """As profundidades das bolsas (lado maior, lado menor), em metros."""
    try:
        D = max(dns)
        d = min(dns)
    except Exception:  # noqa: BLE001
        return 0.0, 0.0
    tabela = {"reducao": REDUCAO_EG, "bucha_reducao": BUCHA_AF,
              "luva_reducao": LUVA_AF,
              "luva": LUVA_AF}.get(tipo) or []
    for it in tabela:
        if it[0] == D and it[1] == d:
            if len(it) >= 5:
                # A ORDEM das duas bolsas muda entre as tabelas (a de
                # esgoto lista a maior primeiro, a de água a menor). Em
                # vez de confiar na posição, ordena pelo TAMANHO: assim
                # vale para qualquer tabela que se acrescente.
                b1, b2 = float(it[3]), float(it[4])
                return max(b1, b2) / 1000.0, min(b1, b2) / 1000.0
            return it[3] / 1000.0, it[3] / 1000.0
    return 0.0, 0.0


#: Fatores do perfil da REDUÇÃO, MEDIDOS no sólido do usuário
#: («resolvido 100x75», 313 faces). Substituem a estimativa anterior, que
#: deixava o corpo pequeno mais fino que o tubo grande e sumia com a
#: angulação:
#:   bolsa 67,8 / DN100(50) = 1,356   corpo 56,3 / 50 = 1,126
#:   bolsa 53,6 / DN75(37,5) = 1,429  corpo 44,4 / 37,5 = 1,184
FATOR_CORPO = 1.126       # raio do corpo (lado maior)
FATOR_SOQUETE = 1.356     # raio da bolsa (lado maior)
FATOR_CORPO_MENOR = 1.184     # corpo do lado reduzido
FATOR_SOQUETE_MENOR = 1.429   # bolsa do lado reduzido
#: A angulação entre os dois corpos: 16,6 mm no desenho de 132 mm = 12,6 %
FATIA_ANGULACAO = 0.126
#: Numa entrada REDUZIDA o corpo pequeno fica pequeno demais (DN50 daria
#: raio 32 mm, mais fino que o tubo de DN100, que tem 50) e o degrau some.
#: Aqui o corpo pequeno é elevado ao menos a 1,6 x o raio do SEU tubo — a
#: proporção da peça de fábrica, em que o corpo menor ainda envolve o tubo
#: com folga. Sem isto a redução lia como um tubo solto entre duas abas.
FATOR_CORPO_REDUZIDO = 1.60     # raio do corpo MENOR (entrada reduzida)
#: No corte do usuário o corpo menor tem 52,34 para 66,02 do maior = 0,793.
#: Com a proporção só do DN, DN75/100 daria 0,75 — perto, mas o desenho é
#: a medida real da peça; esta razão garante que o degrau apareça sempre,
#: seja qual for a diferença entre as bitolas.
RAZAO_CORPO_REDUZIDO = 0.79


#: Ângulo máximo (graus) para uma aresta longitudinal ficar suave. 40° é o
#: valor que a preferência do IngeTrazo usa para esconder todas as arestas
#: das conexões. O TUBO continua em 30° — em tubo fino, 40° suavizaria
#: também as arestas do anel (5 mm de espessura ficam a 11° do eixo).
ANG_SUAVE = 35.0
ANG_SUAVE_TUBO = 40.0

#: Ângulo de suavização das PEÇAS (registros e luvas). 50° esconde
#: todas as arestas longitudinais sem suavizar os anéis.
ANG_SUAVE_REGISTRO = 50.0

#: Cor do volante do registro de GAVETA (para diferenciar do de pressão).
COR_VOLANTE_GAVETA = (0.80, 0.10, 0.10, 1.0)

#: Cor da BUCHA DE LATÃO (dourado) no joelho de terminal.
COR_BUCHA = (0.72, 0.55, 0.20, 1.0)

#: Cor da ESPIGA ROSCADA (latão fosco) no tê com rosca.
COR_ROSCA = (0.62, 0.58, 0.42, 1.0)


def _braco_rosca(tabela: dict, dn: float) -> float:
    """O braço COM ROSCA (cota C) do tê, em metros, pela bitola.

    A tabela do fabricante traz A/B/C por bitola e rosca. Escolhemos a linha
    da bitola e, entre as roscas, a 3/4" (a mais comum em saída de água) —
    se só houver 1/2", usamos ela.
    """
    if not tabela:
        return max(0.045, dn / 1000.0 * 1.8)
    candidatas = [(k, v) for k, v in tabela.items()
                  if k.split("x")[0] == str(int(dn))]
    if not candidatas:
        return max(0.045, dn / 1000.0 * 1.8)
    # prefere 3/4"
    candidatas.sort(key=lambda kv: 0 if kv[0].endswith("3/4") else 1)
    return float(candidatas[0][1].get("C") or 45.0) / 1000.0

#: Raio de curvatura do EIXO, em função do DN, por tipo de peça.
#: A curva 90° é de RAIO LONGO: R = 1,5·DN (é o que a distingue do joelho,
#: cujo raio fica ~1·DN). Antes a curva usava o mesmo braço do joelho e
#: saía com raio de 0,10·DN — praticamente um joelho.
FATOR_RAIO = {"joelho90": 1.0, "curva90": 1.5, "joelho45": 1.0,
              "curva45": 1.2, "joelho90_bucha": 1.0, "joelho90_visita": 1.0}

#: Quanto cada trecho do tubo invade o vizinho (metros). Evita tampas
#: coincidentes na junta — duas tampas no mesmo plano quebram a variedade.
SOBREPOSICAO_TUBO = 0.002

#: Dimensões de referência. Escalam com o DN por fórmulas ajustadas a cotas
#: reais de catálogo (Tigre/Amanco, linhas soldável e esgoto):
#:
#: * cotovelo 90° soldável: A ≈ 1,08·DN + 5 (ponta a face) — 32 mm em DN25,
#:   113 mm em DN100;
#: * tê soldável: largura total A ≈ 2,2·DN + 10, ramo = A/2 — 65 mm em DN25,
#:   230 mm em DN100;
#: * junção Y de esgoto: A ≈ 2,55·DN;
#: * bolsa (soquete): L ≈ 0,5·DN, com anel de batente;
#: * parede: e ≈ 0,055·DN (1,8 mm em DN25, 6,1 mm em DN110).
#:
#: Os coeficientes foram calibrados com base nas medidas dos componentes de
#: referência (gaveta 4,5×5,4×7,5 cm e pressão 8,5×8,8×10 cm, DN25) e nos
#: catálogos Tigre/Amanco:
#
#: | tipo | fórmula (mm) | DN25 | DN100 |
#: |---|---|---|---|
#: | joelho90 | 1,08·DN + 5 | 29 | 110 |
#: | curva90 | 1,36·DN | 34 | 136 |
#: | joelho45 | 0,90·DN + 2 | 24,5 | 92 |
#: | curva45 | 0,98·DN + 2 | 29,5 | 112 |
#: | tê | (2,2·DN + 10)/2 | 27,8 | 110 |
#: | Y | 2,55·DN/2 | 31,9 | 127,5 |
#: | bolsa | 0,5·DN | 12,5 | 50 |
#: | parede | 0,055·DN | 1,8 | 5,5 |
DN_REF = 25
T_COTOVELO_A, T_COTOVELO_B = 1.08, 2.0     # joelho 90: A = a·DN + b (mm)
T_CURVA90_A, T_CURVA90_B = 1.36, 0.0       # curva 90 (raio longo): A = a·DN
T_JOELHO45_A, T_JOELHO45_B = 0.90, 2.0     # joelho 45 (curto)
T_CURVA45_A, T_CURVA45_B = 0.98, 2.0       # curva 45 (raio longo): A ≈ 1,96·DN
T_TE_A, T_TE_B = 2.20, 0.5                 # largura total do tê (mm)
T_Y_A = 2.55                               # largura total da Y de esgoto (mm)
FATOR_PAREDE_DN = 0.055                    # espessura = 0,055·DN

#: Quanto a parede INTERNA do ramo avança para dentro do corpo (·DN).
#: É o contrafuro: só a interna avança, a externa fica na boca.
FATOR_RECUO_INT = 0.6

#: Recuo do ramo para dentro do trecho central (metros).
RECUO_RAMA = 0.06

#: Deslocamento do tubo principal do tê/Y ao longo do eixo (metros).
DESLOCA_TUBO = 0.055

#: Quanto a mais o tubo MENOR avança na junção do joelho com visita (metros).
RECUO_VISITA = 0.031
PAREDE_MIN = 0.0018                        # 1,8 mm
FATOR_BOLSA_DN = 0.5                       # comprimento da bolsa = 0,5·DN
FATOR_BATENTE = 1.06                       # raio do anel de batente
COMP_BATENTE = 0.18                        # comprimento do batente ( fração )


#: Ponto de restauração — só para DESENVOLVIMENTO.
#:
#: ``_salvar_estado_referencia()`` copia o próprio hidraulica.py para uma
#: pasta ao lado a cada início. Isso é útil enquanto a extensão está sendo
#: escrita (voltar à versão de ontem quando a geometria quebra), mas é
#: INACEITÁVEL numa extensão instalada: escreve arquivos na pasta do usuário
#: sem ele pedir — e foi justamente o que o mantenedor do catálogo apontou.
#:
#: Por isso a chamada fica DESLIGADA por padrão. Para ligar, exporte a
#: variável de ambiente HIDRAULICA_DEV=1 antes de abrir o IngeTrazo:
#:
#:     Windows:  set HIDRAULICA_DEV=1   (ou $env:HIDRAULICA_DEV=1)
#:
#: Uma extensão instalada nunca deve escrever nada além da lista de materiais
#: que o usuário mandou salvar.
DESENVOLVEDOR = os.environ.get("HIDRAULICA_DEV", "") not in ("", "0", "false")


def _salvar_estado_referencia():
    """Cria um ponto de restauração da extensão (cópia do arquivo + cópia dos
    modelos de referência conectados, se existirem).

    **Só para desenvolvimento** — ver ``DESENVOLVEDOR`` acima. Nunca é chamada
    no carregamento normal da extensão.

    É um ponto de restauração da *extensão*: permite voltar a esta versão se
    uma mudança posterior estragar a aparência das peças. Grava em
    ``<pasta da extensão>/../restauracao_versao_<versao>`` e retorna o caminho.
    """
    import os
    import shutil

    pasta = Path(__file__).parent
    raiz = pasta.parent
    destino = raiz / f"restauracao_versao_{VERSAO}"
    destino.mkdir(exist_ok=True)

    # cópia do fonte da extensão
    shutil.copy2(pasta / "hidraulica.py", destino / "hidraulica.py")

    # cópia dos modelos de referência conectados, se existirem
    for ref in ("Conexoes.jpg", "cotovelo.jpg", "curva.jpg", "Te.jpg",
                "tela.jpg"):
        arquivo = raiz / ref
        if arquivo.exists():
            shutil.copy2(arquivo, destino / arquivo.name)

    return str(destino)


PONTO_RESTAURACAO = (_salvar_estado_referencia() if DESENVOLVEDOR else None)


def _dn_de(dns) -> float:
    """O DN de referência de uma lista de bitolas (mm)."""
    return float(max(dns)) if dns else float(DN_REF)


def _dn_do_vizinho(dns, i: int) -> float:
    """O DN do i-ésimo lado da peça (a lista pode ter 1 só, repetido)."""
    try:
        if len(dns) > i:
            return float(dns[i])
        return float(dns[0]) if dns else float(DN_REF)
    except Exception:  # noqa: BLE001
        return float(DN_REF)


def _anel_entre(p: QVector3D, eixo: QVector3D, r_fora: float,
                r_dentro: float, esp: float, lados: int = 16):
    """A face ANULAR no degrau de uma redução (coroa circular PLANA).

    É o que faz a peça ler como redução e não como dois tubos soltos: em
    vez de um anel oco (que deixa aresta aberta), cada lado é fechado com
    uma coroa de duas faces — a de cima e a de baixo coincidem, o que dá
    um «sanduíche» de espessura zero e mantém a malha fechada.
    """
    import math

    e = _un(eixo)
    aux = QVector3D(0, 0, 1) if abs(e.z()) < 0.9 else QVector3D(1, 0, 0)
    u = _un(QVector3D.crossProduct(e, aux))
    v = _un(QVector3D.crossProduct(e, u))
    r_fora = max(r_fora, r_dentro + 1e-3)
    r_dentro = max(r_dentro, 1e-4)
    d = e * max(0.001, esp)          # duas faces a uma espessura de parede
    ob, ib = [], []
    ob2, ib2 = [], []
    for i in range(lados):
        g = 2 * math.pi * i / lados
        rad = u * math.cos(g) + v * math.sin(g)
        ob.append(p + rad * r_fora)
        ib.append(p + rad * r_dentro)
        ob2.append(p + d + rad * r_fora)
        ib2.append(p + d + rad * r_dentro)
    faces = []
    for i in range(lados):
        j = (i + 1) % lados
        # a coroa de baixo (fecha o corpo maior)
        faces.append([ob[i], ob[j], ib[j], ib[i]])
        # a coroa de cima (fecha o corpo menor, do outro lado)
        faces.append([ib2[i], ib2[j], ob2[j], ob2[i]])
        # a parede lateral do degrau (externa)
        faces.append([ob2[i], ob2[j], ob[j], ob[i]])
        # a parede lateral interna
        faces.append([ib[i], ib[j], ib2[j], ib2[i]])
    return faces


def _t_da_peca(dns, tipo: str = "joelho90") -> float:
    """O trecho reto da peça (o «T»), em metros, ESCALADO pelo DN.

    É também o quanto o tubo recua para não se sobrepor à peça. Cada tipo tem
    a sua cota de catálogo (Tigre/Amanco):

    | tipo | fórmula (mm) | DN25 | DN100 |
    |---|---|---|---|
    | joelho90 | 1,08·DN + 5 | 29 | 110 |
    | curva90 | 1,36·DN | 34 | 136 |
    | joelho45 | 0,90·DN + 2 | 24,5 | 92 |
    | curva45 | 1,10·DN + 2 | 29,5 | 112 |
    | tê | (2,2·DN + 10)/2 | 27,8 | 110 |
    | Y | 2,55·DN/2 | 31,9 | 127,5 |
    """
    dn = _dn_de(dns)
    # cotas de CATÁLOGO primeiro (A = ponta a face, em mm); a fórmula é o
    # fallback para bitolas fora da tabela.
    tab = {"curva90": "curva_90", "curva45": "curva_45",
           "joelho90": "joelho_90", "joelho45": "joelho_45",
           "joelho90_bucha": "joelho_90",
           "joelho90_visita": "joelho_90"}.get(tipo)
    linha = (DIMENSOES_TIGRE.get(tab) or {}).get(str(int(dn)))
    if linha and linha.get("A"):
        return float(linha["A"]) / 1000.0
    if tipo in ("te", "te_reducao"):
        return (T_TE_A * dn + T_TE_B) / 2.0 / 1000.0
    if tipo in ("y", "y_reducao"):
        return T_Y_A * dn / 2.0 / 1000.0
    if tipo == "curva90":
        return (T_CURVA90_A * dn + T_CURVA90_B) / 1000.0
    if tipo == "joelho45":
        return (T_JOELHO45_A * dn + T_JOELHO45_B) / 1000.0
    if tipo == "curva45":
        return (T_CURVA45_A * dn + T_CURVA45_B) / 1000.0
    return (T_COTOVELO_A * dn + T_COTOVELO_B) / 1000.0


def _esp_da_peca(dn: float) -> float:
    """A espessura de parede da peça, em metros (0,055·DN, mínimo 1,8 mm)."""
    return max(PAREDE_MIN, FATOR_PAREDE_DN * dn / 1000.0)


def _comp_da_bolsa(dn: float, T: float) -> float:
    """O comprimento da bolsa (soquete), em metros: 0,5·DN, ao menos 0,4·T."""
    return max(FATOR_BOLSA_DN * dn / 1000.0, 0.4 * T)


def _cone_oca_in(pa, pa_in, pb, ra, rb, esp, lados=16):
    """CONE OCO com a parede INTERNA avançando além da externa.

    ``pa`` é a boca externa; ``pa_in`` é onde a parede interna começa
    (mais para dentro, em direção ao corpo do trecho). É o contrafuro que
    faz a peça parecer real: só a interna avança, a externa fica na boca.
    """
    import math

    eixo = pb - pa
    L = eixo.length()
    if L < 1e-9 or ra <= 0 or rb <= 0:
        return None
    esp = max(1e-4, min(esp, min(ra, rb) * 0.8))
    w = eixo / L
    aux = QVector3D(0, 0, 1) if abs(w.z()) < 0.9 else QVector3D(1, 0, 0)
    u = _un(QVector3D.crossProduct(w, aux))
    v = _un(QVector3D.crossProduct(w, u))

    def ring(c, rr):
        return [c + (u * math.cos(2.0 * math.pi * i / lados)
                     + v * math.sin(2.0 * math.pi * i / lados)) * rr
                for i in range(lados)]

    ao, bo = ring(pa, ra), ring(pb, rb)
    ai, bi = ring(pa_in, ra - esp), ring(pb, rb - esp)
    faces = []
    for i in range(lados):
        j = (i + 1) % lados
        faces.append([ao[i], bo[i], bo[j], ao[j]])   # parede externa
        faces.append([ai[j], bi[j], bi[i], ai[i]])   # parede interna
        faces.append([ao[i], ao[j], ai[j], ai[i]])   # tampa/contrafuro em pa
        faces.append([bo[j], bo[i], bi[i], bi[j]])   # tampa em pb
    return faces


def _anel(centro: QVector3D, raio: float, u, v, lados: int):
    """Um anel de ``lados`` pontos em torno de ``centro``."""
    import math

    return [centro + (u * math.cos(2.0 * math.pi * i / lados)
                      + v * math.sin(2.0 * math.pi * i / lados)) * raio
            for i in range(lados)]


def _suavizar_curto(mesh, eixo, raio: float, ang_max: float = 30.0) -> int:
    """Suaviza por ÂNGULO apenas (sem o teste de comprimento).

    Em segmentos muito curtos — o anel de batente, por exemplo — o critério
    de comprimento do ``_suavizar_trecho`` erra e deixa a longitudinal dura.
    Aqui vale só a direção: longitudinal (dentro de ``ang_max`` graus do
    eixo) fica suave.
    """
    import math

    cos_lim = math.cos(math.radians(ang_max))
    n = 0
    for edge in list(mesh.edges):
        if getattr(edge, "soft", False):
            continue
        d = edge.b - edge.a
        if d.length() < 1e-12:
            continue
        if abs(QVector3D.dotProduct(d.normalized(), eixo)) < cos_lim:
            continue
        edge.soft = True
        n += 1
    return n


def _casca_oca(pa: QVector3D, pb: QVector3D, raio: float, esp: float,
               lados: int = 16, ext: float = 0.0):
    """CILINDRO OCO E FECHADO de ``pa`` a ``pb``.

    Devolve as faces de um sólido estanque: parede externa, parede interna
    (invertida) e duas tampas ANULARES nas pontas. É isto que fecha os anéis
    — sem as tampas, a peça fica aberta e o Inspetor de Sólidos acusa.

    ``ext`` alonga o cilindro nas duas pontas (para dentro do vizinho). É
    o que evita tampas COINCIDENTES na junta entre dois trechos: duas tampas
    no mesmo plano fazem a malha deixar de ser manifold.
    """
    eixo = pb - pa
    L = eixo.length()
    if L < 1e-9 or raio <= 0:
        return None
    if ext:
        u = eixo / L
        pa = pa - u * ext
        pb = pb + u * ext
        eixo = pb - pa
        L = eixo.length()
    esp = max(1e-4, min(esp, raio * 0.8))
    w = eixo / L
    aux = QVector3D(0, 0, 1) if abs(w.z()) < 0.9 else QVector3D(1, 0, 0)
    u = _un(QVector3D.crossProduct(w, aux))
    v = _un(QVector3D.crossProduct(w, u))
    ao, bo = _anel(pa, raio, u, v, lados), _anel(pb, raio, u, v, lados)
    ai, bi = _anel(pa, raio - esp, u, v, lados), _anel(pb, raio - esp, u, v, lados)
    faces = []
    for i in range(lados):
        j = (i + 1) % lados
        faces.append([ao[i], bo[i], bo[j], ao[j]])   # parede externa
        faces.append([ai[j], bi[j], bi[i], ai[i]])   # parede interna
        faces.append([ao[i], ao[j], ai[j], ai[i]])   # tampa em pa
        faces.append([bo[j], bo[i], bi[i], bi[j]])   # tampa em pb
    return faces


def _cone_oca(pa: QVector3D, pb: QVector3D, ra: float, rb: float,
              esp: float, lados: int = 16):
    """CONE OCO E FECHADO — a redução (raio ``ra`` em ``pa``, ``rb`` em ``pb``)."""
    eixo = pb - pa
    L = eixo.length()
    if L < 1e-9 or ra <= 0 or rb <= 0:
        return None
    esp = max(1e-4, min(esp, min(ra, rb) * 0.8))
    w = eixo / L
    aux = QVector3D(0, 0, 1) if abs(w.z()) < 0.9 else QVector3D(1, 0, 0)
    u = _un(QVector3D.crossProduct(w, aux))
    v = _un(QVector3D.crossProduct(w, u))
    ao, bo = _anel(pa, ra, u, v, lados), _anel(pb, rb, u, v, lados)
    ai, bi = _anel(pa, ra - esp, u, v, lados), _anel(pb, rb - esp, u, v, lados)
    faces = []
    for i in range(lados):
        j = (i + 1) % lados
        faces.append([ao[i], bo[i], bo[j], ao[j]])
        faces.append([ai[j], bi[j], bi[i], ai[i]])
        faces.append([ao[i], ao[j], ai[j], ai[i]])
        faces.append([bo[j], bo[i], bi[i], bi[j]])
    return faces


def _rot(v: QVector3D, axis: QVector3D, ang: float) -> QVector3D:
    """Rotaciona ``v`` em torno de ``axis`` (unitário) por ``ang`` rad."""
    import math

    c, s = math.cos(ang), math.sin(ang)
    return (v * c + QVector3D.crossProduct(axis, v) * s
            + axis * QVector3D.dotProduct(axis, v) * (1.0 - c))


def _frames(pts):
    """Referenciais ao longo da polilinha por TRANSPORTE PARALELO.

    O jeito ingênuo (um ``cross`` com um vetor auxiliar fixo) GIRA o anel
    quando o eixo passa perto do auxiliar — e a peça sai TORCIDA, com a
    malha pinçada. Aqui o referencial é transportado de um ponto ao outro
    pela menor rotação que leva a tangente anterior na seguinte.
    """
    import math

    tang = []
    for i, p in enumerate(pts):
        if i == 0:
            t = _un(pts[1] - p)
        elif i == len(pts) - 1:
            t = _un(p - pts[i - 1])
        else:
            t = _un(pts[i + 1] - pts[i - 1])
        tang.append(t)
    aux = QVector3D(0, 0, 1) if abs(tang[0].z()) < 0.9 else QVector3D(1, 0, 0)
    u = _un(QVector3D.crossProduct(tang[0], aux))
    frames = []
    for i, t in enumerate(tang):
        if i:
            t0 = tang[i - 1]
            ax = QVector3D.crossProduct(t0, t)
            if ax.length() > 1e-9:
                ang = math.acos(max(-1.0, min(1.0, QVector3D.dotProduct(t0, t))))
                u = _rot(u, _un(ax), ang)
        u = _un(u - t * QVector3D.dotProduct(u, t))   # re-ortogonaliza
        frames.append((u, _un(QVector3D.crossProduct(t, u))))
    return frames


def _sweep_oca(pontos, raio, esp: float, lados: int = 16):
    """Varre um anel OCO ao longo da polilinha, fechando as duas pontas.

    Uma única casca estanque (sem tampa interna a cada segmento): os anéis
    usam referenciais por transporte paralelo, então a superfície não torce.

    ``raio`` pode ser um número (tubo) ou uma LISTA, um raio por ponto —
    é assim que a REDUÇÃO vira uma casca só, com o degrau no meio, em vez
    de dois corpos colados (que deixam tampa dentro do sólido e a malha
    deixa de ser fechada).
    """
    pts = [p if isinstance(p, QVector3D) else QVector3D(*p) for p in pontos]
    if len(pts) < 2:
        return []
    if isinstance(raio, (int, float)):
        raios = [float(raio)] * len(pts)
    else:
        raios = [float(x) for x in raio]
        if len(raios) != len(pts):
            raios = [float(max(raios))] * len(pts)
    frames = _frames(pts)
    ao = []
    ai = []
    for p, f, rr in zip(pts, frames, raios):
        e = max(1e-4, min(esp, rr * 0.8))
        ao.append(_anel(p, rr, f[0], f[1], lados))
        ai.append(_anel(p, rr - e, f[0], f[1], lados))
    faces = []
    for k in range(len(pts) - 1):
        for i in range(lados):
            j = (i + 1) % lados
            faces.append([ao[k][i], ao[k + 1][i], ao[k + 1][j], ao[k][j]])
            faces.append([ai[k][j], ai[k + 1][j], ai[k + 1][i], ai[k][i]])
    for i in range(lados):
        j = (i + 1) % lados
        faces.append([ao[0][i], ao[0][j], ai[0][j], ai[0][i]])
        faces.append([ao[-1][j], ao[-1][i], ai[-1][i], ai[-1][j]])
    return faces


def _espiga_rosca(pa: QVector3D, p_dentro: QVector3D, raio: float,
                  comp: float, esp: float, lados: int = 16,
                  dentro: bool = False):
    """A ponta ROSQUEÁVEL: espiga oca com três anéis de rosca.

    Com ``dentro=True`` a rosca fica na FACE INTERNA do bocal (é o que se
    vê numa peça real: a rosca é fêmea, para dentro), e o tubo encosta na
    boca — antes os anéis ficavam à frente da boca, soltos e flutuando.
    """
    d = p_dentro - pa
    L = d.length()
    if L < 1e-9:
        return None
    u = d / L
    if dentro:
        # A rosca fêmea é um REBAIXO: o diâmetro interno tem de ser
        # VISIVELMENTE menor que a boca (0,72 do soquete), senão ela encosta
        # na parede e some da vista — era o que acontecia.
        r_rosca = raio * 0.72
        faces = list(_casca_oca(pa, pa + u * comp, r_rosca, esp, lados) or [])
        for i in range(3):
            # cada filete: um anel levemente maior que o rebaixo, lastrado
            c0 = comp * (0.06 + 0.26 * i)
            faces += list(_casca_oca(
                pa + u * c0, pa + u * (c0 + comp * 0.13),
                r_rosca * 1.10, esp, lados) or [])
        return faces
    faces = list(_casca_oca(pa, pa + u * comp, raio, esp, lados) or [])
    for i in range(3):
        c0 = comp * (0.25 + 0.25 * i)
        faces += list(_casca_oca(pa + u * c0, pa + u * (c0 + comp * 0.10),
                                 raio * 1.05, esp, lados) or [])
    return faces


def _soquete(pa: QVector3D, p_dentro: QVector3D, raio: float,
             comp: float, esp: float, lados: int = 16):
    """O soquete: cilindro oco e fechado da ponta para dentro, com o ANEL DE
    BATENTE na boca — a aba que se vê numa peça real e que recebe o tubo."""
    d = p_dentro - pa
    L = d.length()
    if L < 1e-9:
        return None
    u = d / L
    faces = list(_casca_oca(pa, pa + u * comp, raio, esp, lados) or [])
    # anel de batente: um ressalto curto e um pouco maior na própria ponta
    faces += list(_casca_oca(pa, pa + u * (comp * COMP_BATENTE),
                             raio * FATOR_BATENTE, esp, lados) or [])
    return faces


def _eixo_do_no(vizinhos, no):
    """Separa o trecho que PASSA do RAMO que sai.

    Devolve ``(par_do_trecho, ramo)``: o par de arestas mais colinear é o
    trecho que passa; a aresta que sobra é o ramo. Sem par colinear (Y
    simétrica), o trecho é o par de menor desvio e o ramo é o terceiro.

    Os vizinhos são DEDUPLICADOS: dois ramais que se tocam no mesmo ponto
    entregam o mesmo vizinho duas vezes, e o par repetido daria desvio 0°
    com A == B — a peça sairia degenerada (um anel fino, sem corpo).
    """
    pts = list(dict.fromkeys(tuple(p) for p in vizinhos))
    if len(pts) < 2:
        return None, None
    melhor = None
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            if _chave(pts[i]) == _chave(pts[j]):
                continue
            d = _desvio(pts[i], no, pts[j])
            if melhor is None or d < melhor[0]:
                melhor = (d, i, j)
    if melhor is None:
        return None, None
    _d, i, j = melhor
    par = (pts[i], pts[j])
    ramo = next((p for p in pts if p != par[0] and p != par[1]), None)
    return par, ramo


def gerar_peca(tipo, no, vizinhos, dns, fixacao="soldavel", lados: int = 24,
               bd=None):
    """A malha da peça — e TUDO nela fica suave.

    É o que o usuário faz à mão: selecionar a peça e aplicar a suavização.
    Então suavizamos todas as arestas, inclusive as das tampas — a peça lê
    como fundida, não facetada. As funções ``_gerar_peca_bruta`` ficam
    separadas só para o código ficar legível.
    """
    m = _gerar_peca_bruta(tipo, no, vizinhos, dns, fixacao, lados, bd)
    try:
        _suavizar_tudo(m)
    except Exception:  # noqa: BLE001
        pass
    return m


def _gerar_peca_bruta(tipo, no, vizinhos, dns, fixacao="soldavel",
                      lados: int = 24, bd=None):
    """A malha da peça, procedural e adaptativa.

    ``tipo``      — ``joelho90`` | ``curva45`` | ``y`` | ``te`` | ``reducao``
    ``no``        — o nó (x, y, z) em metros
    ``vizinhos``  — os pontos das arestas que ali chegam (2 ou 3)
    ``dns``       — o DN de cada vizinho, na mesma ordem

    A peça é função dos parâmetros: muda o DN, muda a malha. Não há malha
    congelada — é o que torna a peça adaptativa.

    Quatro coisas fazem ela ler como peça de verdade:

    * **corpo encorpado** (``FATOR_CORPO``) — mais gorda que o tubo;
    * **soquete na ponta** (``FATOR_SOQUETE``) — a aba alargada que recebe
      o tubo, que é o que se vê numa peça real;
    * **parede oca** (espessura ≈ 0,055·DN) — a peça é um SÓLIDO fechado, com
      parede externa, interna e tampas anulares nas pontas;
    * **arestas suavizadas** — as longitudinais ficam ``soft``, como no tubo.

    Cada peça é uma casca estanque por si: se duas se tocam, cada uma fecha
    em si mesma (é o que o Inspetor de Sólidos verifica).
    """
    from core.mesh import Mesh

    no = tuple(no)
    vizinhos = [tuple(v) for v in vizinhos]
    dns = list(dns)
    m = Mesh()
    if not vizinhos:
        return m

    r = [(d / 2.0) / 1000.0 for d in dns]
    dn = _dn_de(dns)
    T = _t_da_peca(dns, tipo)           # trecho reto da peça (e recuo do tubo)
    # Nas REDUÇÕES o comprimento é o da TABELA do fabricante (cota A), não
    # o da fórmula: a peça real é curta e grossa, e é o comprimento que
    # decide quanto o tubo recua. Sem isto a peça fica longa e fina, e o
    # degrau some na vista.
    if tipo in ("reducao", "bucha_reducao", "luva_reducao", "luva"):
        _T_tab = comprimento_da_reducao(dns, tipo)
        if _T_tab > 0:
            T = _T_tab
    _BOLSA_MAIOR, _BOLSA_MENOR = bolsas_da_reducao(dns, tipo)
    # (a tabela da redução é (D, d, A, B_menor, C_maior): o 4º é a MENOR)
    rb = max(r) * FATOR_CORPO           # raio do corpo
    rs = max(r) * FATOR_SOQUETE         # raio do soquete
    esp = _esp_da_peca(dn)              # espessura de parede
    cs = _comp_da_bolsa(dn, T)          # comprimento da bolsa
    N = QVector3D(*no)

    def _add(faces, cor=None):
        # A malha sai de dentro para fora: o Inspetor de Sólidos acusa
        # "faces invertidas" e o volume fica indefinido. Inverter a ordem
        # dos vértices resolve todas de uma vez.
        for f in faces:
            face = m.add_face(list(reversed(f)))
            if cor is not None and face is not None:
                try:
                    face.attrs["color"] = cor
                except Exception:  # noqa: BLE001
                    pass

    def _suaviza(pontos, raio, esp=0.0):
        """Suaviza as longitudinais de CADA segmento varrido.

        Duas passadas: uma com o raio EXTERNO e outra com o INTERNO. A
        parede interna é mais fina, e o critério de comprimento do
        ``_suavizar_trecho`` (que compara com a corda do anel) erra se
        receber o raio externo — as longitudinais internas ficariam duras.
        """
        for a_p, b_p in zip(pontos, pontos[1:]):
            d = QVector3D(*b_p) - QVector3D(*a_p)
            comp = d.length()
            if comp <= 1e-9:
                continue
            _suavizar_trecho(m, _un(d), comp, raio, ANG_SUAVE)
            if esp:
                _suavizar_trecho(m, _un(d), comp, raio - esp, ANG_SUAVE)
            _suavizar_curto(m, _un(d), raio, ANG_SUAVE)

    if tipo == "joelho90_visita":
        # O joelho é formado pelos DOIS tubos de MAIOR diâmetro; o menor
        # entra na PONTA (axial, no fundo da curva) — é a visita.
        pts = list(dict.fromkeys(tuple(v) for v in vizinhos))
        if len(pts) < 3:
            return m
        # o vizinho de menor dn é a visita
        iv = min(range(len(pts)), key=lambda i: dns[i] if i < len(dns) else 0)
        w = _un(QVector3D(*pts[iv]) - N)
        grandes = [pts[i] for i in range(len(pts)) if i != iv]
        u = _un(QVector3D(*grandes[0]) - N)
        v = _un(QVector3D(*grandes[1]) - N)
        A = N + u * T
        B = N + v * T
        pontos, n = [], 6
        for i in range(n + 1):
            t = i / n
            p = A * ((1 - t) ** 2) + N * (2 * (1 - t) * t) + B * (t ** 2)
            pontos.append((p.x(), p.y(), p.z()))
        _add(_sweep_oca(pontos, rb, esp, lados))
        _suaviza(pontos, rb, esp)
        for ponta in (A, B):
            s = _soquete(ponta, N, rs, cs, esp, lados)
            if s:
                _add(s)
                _suaviza([(ponta.x(), ponta.y(), ponta.z()),
                          (N.x(), N.y(), N.z())], rs, esp)
        # a visita: entra axialmente pelo fundo da curva
        # a visita termina em T (onde o tubo menor é cortado) — assim encosta
        Cv = N + w * T
        c = _casca_oca(N - w * (rb * 0.4), Cv, rb * 0.45, esp * 0.8, lados)
        if c:
            _add(c)
            _suaviza([(N.x(), N.y(), N.z()),
                      (Cv.x(), Cv.y(), Cv.z())], rb * 0.45, esp * 0.8)
        s = _soquete(Cv, N, rs * 0.5, cs * 0.5, esp * 0.8, lados)
        if s:
            _add(s)
        return m

    if tipo in ("joelho90", "curva90", "curva45", "joelho45", "joelho90_bucha"):
        if len(vizinhos) < 2:
            return m
        a, b = vizinhos[0], vizinhos[1]
        u = _un(QVector3D(*a) - N)     # do nó para o vizinho
        v = _un(QVector3D(*b) - N)
        A = N + u * T
        B = N + v * T
        # Braço do ARCO: o ponto onde a curva começa a dobrar. Sai do RAIO
        # do eixo (R·tan(θ/2)), não do comprimento da peça. Sem isto a curva
        # saía com raio de 0,10·DN e parecia um joelho.
        dn_proprio = min(dns) if dns else 25
        # RAIO de catálogo: o R da tabela do fabricante (curva 90° DN25 = 64
        # mm). O FATOR_RAIO é só o FALLBACK quando a bitola não está na
        # tabela — usar 1,5·DN fixo deixava a curva menor que a real em
        # quase todas as bitolas (DN110: 165 mm contra 131 mm de catálogo).
        tab = {"curva90": "curva_90", "curva45": "curva_45",
               "joelho90": "joelho_90", "joelho45": "joelho_45",
               "joelho90_bucha": "joelho_90",
               "joelho90_visita": "joelho_90"}.get(tipo)
        linha = (DIMENSOES_TIGRE.get(tab) or {}).get(str(int(dn_proprio)))
        if linha and linha.get("R"):
            R = float(linha["R"]) / 1000.0
        else:
            R = FATOR_RAIO.get(tipo, 1.0) * dn_proprio / 1000.0
        ang = _desvio(tuple(a), (N.x(), N.y(), N.z()), tuple(b))
        meia = max(1.0, min(89.0, ang / 2.0))
        braco = R * math.tan(math.radians(meia))
        # o arco NÃO pode passar da boca da peça, mas a curva larga precisa
        # de braço maior: o T da curva já é calculado para isso (1,36·DN).
        braco = min(braco, T * 1.6)
        A_c = N + u * braco
        B_c = N + v * braco
        pontos, n = [], 10
        for i in range(n + 1):
            t = i / n
            p = A_c * ((1 - t) ** 2) + N * (2 * (1 - t) * t) + B_c * (t ** 2)
            pontos.append((p.x(), p.y(), p.z()))
        _add(_sweep_oca(pontos, rb, esp, lados))
        _suaviza(pontos, rb, esp)
        # Uma ponta soldável (soquete) e, se for o caso, a outra com rosca.
        s = _soquete(A, N, rs, cs, esp, lados)
        if s:
            _add(s)
            _suaviza([(A.x(), A.y(), A.z()), (N.x(), N.y(), N.z())], rs, esp)
        if fixacao == "soldavel_rosca":
            # a rosca é FÊMEA e fica DENTRO do bocal (como na peça real):
            # começa na boca (B) e desce para o corpo
            e = _espiga_rosca(B, B - v * min(cs, (B - N).length() * 0.9),
                              rs, cs, esp, lados, dentro=True)
            if e:
                _add(e, cor=COR_ROSCA)
                _suaviza([(B.x(), B.y(), B.z()), (N.x(), N.y(), N.z())], rs, esp)
        else:
            s = _soquete(B, N, rs, cs, esp, lados)
            if s:
                _add(s)
                _suaviza([(B.x(), B.y(), B.z()), (N.x(), N.y(), N.z())], rs, esp)
        if tipo == "joelho90_bucha":
            # A bucha é um REBAIXO de latão DENTRO da boca: menor que o
            # soquete, para a parede do soquete ficar visível em volta dela
            # (antes era 1,10× o soquete e sumia por trás da parede).
            pontas = [A, B]
            idx = int(bd.get("bucha_idx", 1)) if isinstance(bd, dict) else 1
            idx = 1 if idx else 0
            p_b = pontas[idx]
            dir_b = u if idx == 0 else v
            rb_b = rs * 0.70
            comp_b = min(cs * 0.6, T * 0.55)
            c = _casca_oca(p_b - dir_b * comp_b, p_b,
                           rb_b, esp * 1.3, lados)
            if c:
                _add(c, cor=COR_BUCHA)
                _suaviza([(p_b.x(), p_b.y(), p_b.z()),
                          (N.x(), N.y(), N.z())], rb_b, esp)
            for i in range(3):
                c0 = comp_b * (0.08 + 0.26 * i)
                g = _casca_oca(p_b - dir_b * (c0 + comp_b * 0.13),
                               p_b - dir_b * c0, rb_b * 1.12, esp * 1.3,
                               lados)
                if g:
                    _add(g, cor=COR_BUCHA)
        if tipo == "joelho90_visita":
            # a VISITA: um ramal curto para inspeção, perpendicular ao plano
            # do cotovelo, proporcional ao DN.
            bis = _un(u + v)
            vv = QVector3D.crossProduct(bis, QVector3D(0, 0, 1))
            if vv.length() < 1e-6:
                vv = QVector3D.crossProduct(bis, QVector3D(1, 0, 0))
            vv = _un(vv)
            Cv = N + vv * (T * 0.7)
            c = _casca_oca(N - vv * (rb * 0.4), Cv, rb * 0.35, esp * 0.7, lados)
            if c:
                _add(c)
                _suaviza([(N.x(), N.y(), N.z()),
                          (Cv.x(), Cv.y(), Cv.z())], rb * 0.35, esp * 0.7)
            s = _soquete(Cv, N, rs * 0.4, cs * 0.4, esp * 0.7, lados)
            if s:
                _add(s)
        return m

    if tipo == "luva":
        # Dois extremos que se encontram: uma luva reta entre eles.
        #
        # SE OS DNs DIFEREM, a peça é uma LUVA DE REDUÇÃO: o corpo tem o
        # diâmetro de cada lado e o degrau no meio — a mesma forma da
        # redução. Antes usava um raio só (o maior) e o resultado era um
        # cilindro reto, que não se lê como redução na viewport.
        pts = list(dict.fromkeys(tuple(v) for v in vizinhos))
        if len(pts) < 2:
            return m
        a, b = pts[0], pts[1]
        A = N + _un(QVector3D(*a) - N) * T
        B = N + _un(QVector3D(*b) - N) * T
        if (A - B).length() < 1e-6:
            return m
        dn_a = _dn_do_vizinho(dns, 0)
        dn_b = _dn_do_vizinho(dns, 1)
        if abs(dn_a - dn_b) > 1e-6 and len(r) >= 2:
            # perfil escalonado, metade para cada corpo
            if dn_a >= dn_b:
                p_g, p_p, r_g, r_p = A, B, r[0], r[1]
            else:
                p_g, p_p, r_g, r_p = B, A, r[1], r[0]
            rg = r_g * FATOR_CORPO
            rp = r_p * FATOR_CORPO_MENOR
            u = _un(p_p - p_g)
            L = (p_p - p_g).length()
            # PERFIL MEDIDO no sólido «resolvido 100x75» do usuário.
            # Proporções do desenho (metade de 132 mm):
            #   bolsa   0 .. 13,7  = 10,4 %   ← o anel da boca
            #   corpo   13,7..61,0 = 35,8 %   ← o corpo GRANDE
            #   angul.  61,0..77,6 = 12,6 %   ← o cone que une os dois
            #   menor   77,6..132  = 41,2 %   ← corpo MENOR + bolsa
            # Importante: o corpo NÃO tem o comprimento da BOLSA (cota C
            # da tabela) — a bolsa é só o anel da boca. Confundir os dois
            # fazia o corpo grande ocupar metade da peça e a angulação sair
            # enorme, com o degrau no lugar errado.
            corpo_g = max(min(0.358 * L, 0.42 * L), 0.06 * L)
            ang = max(min(0.126 * L, 0.18 * L), 0.004)
            c = _sweep_oca(
                [p_g,
                 p_g + u * corpo_g,
                 p_g + u * (corpo_g + ang),
                 p_p],
                [rg, rg, rp, rp], esp, lados)
            if c:
                _add(c)
                _suaviza([(p_g.x(), p_g.y(), p_g.z()),
                          (p_p.x(), p_p.y(), p_p.z())], rg, esp)
        else:
            c = _casca_oca(A, B, rb, esp, lados)
            if c:
                _add(c)
                _suaviza([(A.x(), A.y(), A.z()), (B.x(), B.y(), B.z())],
                         rb, esp)
        # SOQUETES nas duas bocas. O raio do soquete tem de ser o do SEU
        # lado: usar o maior (rs) nos dois deixava a aba do lado pequeno
        # maior que o corpo dele, e o degrau desaparecia — a peça lia como
        # um tubo grosso com duas abas iguais, não como redução.
        if abs(dn_a - dn_b) > 1e-6 and len(r) >= 2:
            # cada bola usa o raio MEDIDO do seu lado (grande 1,356 /
            # pequeno 1,429 no sólido do usuário)
            rs_a = r[0] * (FATOR_SOQUETE if dn_a >= dn_b
                           else FATOR_SOQUETE_MENOR)
            rs_b = r[1] * (FATOR_SOQUETE if dn_b > dn_a
                           else FATOR_SOQUETE_MENOR)
        else:
            rs_a = rs_b = rs
        for ponta, dentro, rr in ((A, N, rs_a), (B, N, rs_b)):
            s = _soquete(ponta, dentro, rr, cs, esp, lados)
            if s:
                _add(s)
                _suaviza([(ponta.x(), ponta.y(), ponta.z()),
                          (dentro.x(), dentro.y(), dentro.z())], rr, esp)
        return m

    if tipo == "reducao":
        # REDUÇÃO — a forma da peça real (a foto do catálogo): corpo MAIOR
        # em metade do comprimento, degrau, e corpo MENOR na outra metade.
        #
        # É UMA casca só, com raio por ponto: dois corpos colados deixam
        # a tampa de um dentro do outro, e a malha deixa de ser fechada
        # (o Inspetor acusava aresta usada 4 vezes). Com o raio variando
        # ao longo da MESMA casca, a superfície é contínua.
        if len(vizinhos) < 2:
            return m
        a, b = vizinhos[0], vizinhos[1]
        u = _un(QVector3D(*a) - N)
        v = _un(QVector3D(*b) - N)
        dn_a = _dn_do_vizinho(dns, 0)
        dn_b = _dn_do_vizinho(dns, 1)
        if dn_a >= dn_b:
            u_g, u_p = u, v            # grande em A, pequeno em B
            r_g, r_p = r[0], r[1]
        else:
            u_g, u_p = v, u
            r_g, r_p = r[1], r[0]
        rg = r_g * FATOR_CORPO
        # o corpo pequeno precisa de folga maior: com o fator do corpo
        # comum ele fica mais fino que o tubo do lado grande e o degrau
        # some na vista
        rp = r_p * FATOR_CORPO_MENOR
        # PERFIL medido no corte do usuário (componente «redução 100x75»):
        # o corpo MAIOR fica no começo (junto à boca grande), o DEGRAU vem
        # logo depois, e o corpo MENOR segue até a boca pequena. Não é
        # «metade a metade» em torno do centro: era isso que fazia a peça
        # sair com o degrau no meio e não ler como redução.
        #
        # Proporções tiradas do desenho (148,8 mm de comprimento):
        #   corpo maior  17,3 mm  = 11,6 %
        #   degrau        1,7 mm  =  1,1 %
        #   resto (menor) 129,8 mm
        # As fatias acompanham as COTAS DE BOLSA da tabela: a bolsa do
        # lado maior (cota C) define onde acaba o corpo maior.
        fatia_g = _BOLSA_MAIOR or (0.12 * T)
        fatia_g = max(min(fatia_g, 0.45 * T), 0.02 * T)
        trans = max(min(0.02 * T, 0.006), 0.0015)
        p_boca_g = N + u_g * T
        p_fim_g = N + u_g * fatia_g
        p_ini_p = N + u_g * (fatia_g + trans)
        p_boca_p = N + u_p * T
        corpo = _sweep_oca(
            [p_boca_g, p_fim_g, p_ini_p, p_boca_p],
            [rg, rg, rp, rp], esp, lados)
        if corpo:
            _add(corpo)
            _suaviza([(p_boca_g.x(), p_boca_g.y(), p_boca_g.z()),
                      (p_fim_g.x(), p_fim_g.y(), p_fim_g.z()),
                      (p_ini_p.x(), p_ini_p.y(), p_ini_p.z()),
                      (p_boca_p.x(), p_boca_p.y(), p_boca_p.z())],
                     rg, esp)
        # SOQUETES nas duas bocas, cada um com o COMPRIMENTO da sua bolsa
        # (cota B do lado menor, cota C do lado maior) e o raio do seu
        # lado. Antes usava o mesmo cs nos dois: a aba tampava o degrau.
        cs_g = _BOLSA_MAIOR or cs
        cs_p = _BOLSA_MENOR or cs
        for ponta, dentro, rr, cc in (
                (p_boca_g, N, r_g * FATOR_SOQUETE, cs_g),
                (p_boca_p, N, r_p * FATOR_SOQUETE, cs_p)):
            s = _soquete(ponta, dentro, rr, cc, esp, lados)
            if s:
                _add(s)
                _suaviza([(ponta.x(), ponta.y(), ponta.z()),
                          (dentro.x(), dentro.y(), dentro.z())], rr, esp)
        return m

    if tipo == "cruzeta":
        # Quatro aberturas: dois trechos que se cruzam. Cada trecho é uma
        # peça contínua com soquetes nas duas pontas.
        pts = list(dict.fromkeys(tuple(v) for v in vizinhos))
        usados: set = set()
        pares = []
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                if i in usados or j in usados:
                    continue
                if _desvio(pts[i], no, pts[j]) <= TOL_RETO:
                    pares.append((pts[i], pts[j]))
                    usados.add(i)
                    usados.add(j)
        for a, b in pares:
            A = N + _un(QVector3D(*a) - N) * T
            B = N + _un(QVector3D(*b) - N) * T
            c = _casca_oca(A, B, rb, esp, lados)
            if c:
                _add(c)
                _suaviza([(A.x(), A.y(), A.z()), (B.x(), B.y(), B.z())], rb, esp)
            for ponta, dentro in ((A, N), (B, N)):
                s = _soquete(ponta, dentro, rs, cs, esp, lados)
                if s:
                    _add(s)
                    _suaviza([(ponta.x(), ponta.y(), ponta.z()),
                              (dentro.x(), dentro.y(), dentro.z())], rs, esp)
        return m

    if tipo in ("y", "te", "y_reducao", "te_reducao", "te_rosca"):
        # O trecho que PASSA é uma peça contínua (uma casca só, tampas nas
        # duas pontas); o RAMO é outra. Se o trecho fosse duas hastes, as
        # tampas do nó coincidiriam e a malha deixaria de ser manifold.
        par, ramo = _eixo_do_no(vizinhos, no)
        if par is None:
            return m
        A = N + _un(QVector3D(*par[0]) - N) * T
        B = N + _un(QVector3D(*par[1]) - N) * T
        c = _casca_oca(A, B, rb, esp, lados)
        if c:
            _add(c)
            _suaviza([(A.x(), A.y(), A.z()), (B.x(), B.y(), B.z())], rb, esp)
        for ponta, dentro in ((A, N), (B, N)):
            s = _soquete(ponta, dentro, rs, cs, esp, lados)
            if s:
                _add(s)
                _suaviza([(ponta.x(), ponta.y(), ponta.z()),
                          (dentro.x(), dentro.y(), dentro.z())], rs, esp)
        if ramo is not None:
            # O ramo pode ser MENOR (tê/y com redução): o DN DELE vem da lista,
            # não do maior. É o que o ramal derivado tem bitola diferente.
            dn_ramo = next((d for v, d in zip(vizinhos, dns)
                            if tuple(v) == ramo), _dn_de(dns))
            rb_ramo = (dn_ramo / 2.0) / 1000.0 * FATOR_CORPO
            rs_ramo = (dn_ramo / 2.0) / 1000.0 * FATOR_SOQUETE
            esp_ramo = _esp_da_peca(dn_ramo)
            w = _un(QVector3D(*ramo) - N)
            # O ramo começa FORA do trecho (rb + 2%): a tampa dele encostava
            # na parede do trecho e a interseção criava arestas usadas 3
            # vezes (não-manifold). O vão de 2% é invisível na escala da
            # peça e cada sólido fica estanque por si.
            C0 = N + w * (rb * 1.02)
            C = N + w * T
            # Só a parede INTERNA avança para dentro do corpo (contrafuro),
            # proporcional ao DN do ramo. A externa fica na boca.
            C_in = C0 - w * (FATOR_RECUO_INT * dn_ramo / 1000.0)
            c = _cone_oca_in(C0, C_in, C, rb_ramo, rb_ramo, esp_ramo, lados)
            if c:
                _add(c)
                _suaviza([(C0.x(), C0.y(), C0.z()),
                          (C.x(), C.y(), C.z())], rb_ramo, esp_ramo)
            s = _soquete(C, N, rs_ramo, cs, esp_ramo, lados)
            if s:
                _add(s)
                _suaviza([(C.x(), C.y(), C.z()),
                          (N.x(), N.y(), N.z())], rs_ramo, esp_ramo)
        if tipo == "te_rosca" and ramo is not None:
            # O RAMO do tê com rosca é uma ESPIGA ROSCADA (BSP), não um
            # soquete: é ali que a torneira/chuveiro entra. O comprimento
            # vem da cota C da tabela do fabricante (braço com rosca).
            dn_ramo = next((d for v, d in zip(vizinhos, dns)
                            if tuple(v) == ramo), _dn_de(dns))
            w = _un(QVector3D(*ramo) - N)
            rb_r = (dn_ramo / 2.0) / 1000.0 * FATOR_CORPO
            rs_r = (dn_ramo / 2.0) / 1000.0 * FATOR_SOQUETE
            esp_r = _esp_da_peca(dn_ramo)
            linha = (DIMENSOES_TIGRE.get("reducoes", {})
                     .get("te_rosca", {}) or {})
            braco = _braco_rosca(linha, dn_ramo)
            # A rosca é FÊMEA e fica DENTRO do bocal: começa na própria boca
            # (C) e desce para o corpo. Antes ela era desenhada à FRENTE da
            # boca (ponta = C + w·...), e aparecia solta, flutuando.
            fundo = C - w * min(braco, max(0.012, (C - C0).length() * 0.9))
            e = _espiga_rosca(C, fundo, rs_r, rs_r * 0.75, esp_r, lados,
                              dentro=True)
            if e:
                _add(e, cor=COR_ROSCA)
                _suaviza([(fundo.x(), fundo.y(), fundo.z()),
                          (C.x(), C.y(), C.z())], rs_r, esp_r)
        return m

    return m


# ---------------------------------------------------------------------------
# Materialização: da proposta à peça no documento
# ---------------------------------------------------------------------------

def inventario_do_documento(scene) -> list:
    """As peças já materializadas, lidas dos grupos do documento.

    Varre também os FILHOS: as peças ficam dentro do grupo do ramal, então
    olhar só a raiz não as encontra (e o tubo não recua).
    """
    saida = []

    def anda(grupos, prof=0):
        for g in grupos:
            ext = getattr(g, "ext", None)
            if isinstance(ext, dict):
                d = ext.get(KEY)
                if isinstance(d, dict) and d.get("peca"):
                    saida.append((g, d["peca"]))
            if prof < 6:
                anda(getattr(g, "children", None) or [], prof + 1)

    try:
        raiz = list(scene.groups)
    except Exception:  # noqa: BLE001
        return saida
    anda(raiz)
    return saida


def _sincronizar_nos_das_pecas(sc) -> int:
    """Grava no RAMAL os nós que as peças usaram (cruzamentos e fusões).

    A detecção funde pontas e parte trechos em memória, mas o ``nos`` e os
    ``trechos`` gravados no ramal continuam com os do desenho original. Sem
    gravar de volta, a peça nasce num nó que o tubo não tem e o tubo não
    recua até ela — a peça «desalinha».
    """
    # ramal -> lista de pontos novos que as peças criaram
    usados: dict = {}
    for g, p in inventario_do_documento(sc):
        no = tuple(p.get("no") or ())
        if not no:
            continue
        for r in (p.get("ramais") or []):
            usados.setdefault(r, set()).add(no)
        # o nó da peça pode não estar no ramal: os VIZINHOS dizem onde ele
        # entra no trecho (o cruzamento entre dois pontos)
        for v in (p.get("vizinhos") or []):
            for r in (p.get("ramais") or []):
                usados.setdefault(r, set()).add(tuple(v))

    n = 0
    for grupo in sc.groups:
        e = getattr(grupo, "ext", None)
        if not (isinstance(e, dict) and isinstance(e.get(KEY), dict)):
            continue
        d = e[KEY]
        if "peca" in d or "registro" in d or "luva" in d:
            continue
        ramal = d.get("ramal") or grupo.name
        novos = usados.get(ramal)
        if not novos:
            continue
        # pontos conhecidos do ramal
        atuais = {_chave(tuple(t)) for t in (d.get("nos") or [])}
        faltam = [p for p in novos if _chave(p) not in atuais]
        if not faltam:
            continue
        # insere cada nó novo no trecho que o contém (parte o trecho)
        trechos = trechos_do_ramal(d)
        for p in faltam:
            melhor = None
            for i, t in enumerate(trechos):
                a, b = t["a"], t["b"]
                v = [b[k] - a[k] for k in range(3)]
                L2 = sum(x * x for x in v)
                if L2 < 1e-12:
                    continue
                w = [p[k] - a[k] for k in range(3)]
                ss = max(0.0, min(1.0, sum(w[k] * v[k] for k in range(3)) / L2))
                proj = tuple(a[k] + v[k] * ss for k in range(3))
                dist = sum((p[k] - proj[k]) ** 2 for k in range(3)) ** 0.5
                if melhor is None or dist < melhor[0]:
                    melhor = (dist, i, p)
            if melhor and melhor[0] <= TOL_ENCONTRO:
                _d, i, ponto = melhor
                t = trechos[i]
                # usa o NÓ DA PEÇA (p) como ponto canônico: é ele que a peça
                # vai usar, então o tubo tem de ter exatamente esse nó
                trechos[i:i + 1] = [
                    {"a": tuple(t["a"]), "b": tuple(p), "dn": t["dn"]},
                    {"a": tuple(p), "b": tuple(t["b"]), "dn": t["dn"]}]
        novo = dict(d)
        novo["trechos"] = [{"a": list(t["a"]), "b": list(t["b"]),
                            "dn": t["dn"]} for t in trechos]
        antigos = [tuple(x) for x in (d.get("nos") or [])]
        if not antigos:
            antigos = [tuple(t["a"]) for t in trechos]
        # reconstrói o percurso na ordem dos trechos
        nos = []
        for t in trechos:
            for q in (tuple(t["a"]), tuple(t["b"])):
                if not nos or _chave(nos[-1]) != _chave(q):
                    nos.append(q)
        novo["nos"] = [list(x) for x in nos]
        grupo.ext = dict(grupo.ext)
        grupo.ext[KEY] = novo
        n += 1
    return n


def _criar_pecas(sc, juntas) -> list:
    """Cria as peças no documento (dentro de uma mutação em curso).

    As peças ficam DENTRO do grupo do ramal a que pertencem (filhas), não
    soltas na cena — assim a árvore mostra a tubulação e as suas conexões
    juntas, e a prancha isométrica sai com tudo no lugar.
    """
    from core.group import Group

    # mapa ramal → grupo
    dono = {}
    for g in sc.groups:
        e = getattr(g, "ext", None)
        if isinstance(e, dict) and isinstance(e.get(KEY), dict):
            r = e[KEY]
            if "peca" not in r and "registro" not in r and "luva" not in r:
                dono[r.get("ramal") or g.name] = g

    def _pai(j):
        for r in (j.get("ramais") or []):
            p = dono.get(r)
            if p is not None:
                return p
        return None

    feitos = []
    for j in juntas:
        tipo = j.get("tipo")
        item = j.get("catalogo")
        if isinstance(item, str):          # a proposta guarda o código
            item = next((p for p in CATALOGO
                         if p.get("codigo") == item), None)
        if not item:
            item = resolver(tipo, j.get("dn"), j.get("dn_jusante"),
                            j.get("fixacao") or "soldavel", j.get("sistema"))
        if not item:
            continue
        no = tuple(j["no"])
        viz = j.get("vizinhos") or []
        dns = j.get("dns") or [j.get("dn")] * len(viz)
        if len(viz) < 2:
            continue
        # no joelho com bucha, a bucha vai no lado do TUBO MENOR (o trecho
        # curto que vai para o aparelho)
        bd = None
        if tipo == "joelho90_bucha":
            lado = j.get("bucha_lado")
            idx = 1
            if lado:
                for i, v in enumerate(viz):
                    if _chave(v) == _chave(lado):
                        idx = i
                        break
            bd = {"bucha_idx": idx}
        mesh = gerar_peca(tipo, no, viz, dns, item.get("fixacao", "soldavel"),
                          bd=bd)
        if not mesh.faces:
            continue
        rotulo = f"{nome_peca(tipo)} DN{j.get('dn')}"
        g = Group(mesh, name=f"{rotulo} · {', '.join(j.get('ramais') or [])}")
        g.ext = {KEY: {"peca": {
            "tipo": tipo, "codigo": item["codigo"],
            "dn": j.get("dn"), "dn_j": j.get("dn_jusante"),
            "no": list(no), "ramais": j.get("ramais") or [],
            "vizinhos": [list(v) for v in viz],
            "dns": list(dns),
            "ends": _ends_da_peca(tipo, no, viz, dns),
            "sistema": j.get("sistema") or "AF",
            "fixacao": item.get("fixacao"),
            "preco": item.get("preco"),
            "norma": item.get("norma"),
            "origem": "manual", "versao": 2}}}
        try:
            g.material = {"color": _cor(j.get("sistema") or "AF")[:3],
                          "opacity": 1.0}
        except Exception:  # noqa: BLE001
            pass
        try:
            g.layer = _garantir_camada_ramal(
                sc, j.get("sistema") or "AF",
                (j.get("ramais") or [""])[0])
        except Exception:  # noqa: BLE001
            pass
        try:
            g.ifc = {"class": "IfcPipeFitting", "name": rotulo}
        except Exception:  # noqa: BLE001
            pass
        pai = _pai(j)
        if pai is not None:
            try:
                pai.children.append(g)
            except Exception:  # noqa: BLE001
                sc.groups.append(g)
        else:
            sc.groups.append(g)
        feitos.append(g)
    # O tubo recua até a ponta de cada soquete: sem isto a tubulação
    # atravessaria a peça. O eixo (o dado) não muda.
    # Primeiro GRAVA os nós que a detecção criou (fusões/cruzamentos) no
    # ramal — senão a peça fica num nó que o tubo não tem.
    try:
        _sincronizar_nos_das_pecas(sc)
    except Exception:  # noqa: BLE001
        pass
    regerar_tubos(sc)
    return feitos


def _regerar_completo(sc, grupos, sis: str, dn: int) -> list:
    """Reconstrói ramais, peças e registros com o novo sistema/DN.

    Mudar só o ``group.ext`` não muda a geometria: o tubo continua com o DN
    antigo e as peças/registros idem. Aqui tudo é refeito junto — tubo,
        peças derivadas e registros (com as suas luvas) — numa única mutação.
    """
    from core.group import Group

    # mapa ramal → grupo, para INCLUIR as peças dentro do grupo do ramal
    dono = {}
    for g in sc.groups:
        e = getattr(g, "ext", None)
        if isinstance(e, dict) and isinstance(e.get(KEY), dict):
            r = e[KEY]
            if "peca" not in r and "registro" not in r and "luva" not in r:
                dono[r.get("ramal") or g.name] = g

    feitos: list = []
    # dados dos registros antes de remover (para recriá-los)
    registros: list = []
    for g in list(sc.groups):
        e = getattr(g, "ext", None)
        if isinstance(e, dict) and isinstance(e.get(KEY), dict):
            r = e[KEY].get("registro")
            if r:
                registros.append(dict(r))

    for grupo in grupos:
        ext = getattr(grupo, "ext", None)
        if not (isinstance(ext, dict) and isinstance(ext.get(KEY), dict)):
            continue
        d = ext[KEY]
        if "peca" in d or "registro" in d or "luva" in d:
            continue
        ramal = d.get("ramal") or grupo.name
        novo = dict(d)
        novo["sistema"] = sis
        novo["dn"] = int(dn)
        novo["trechos"] = [[list(t["a"]), list(t["b"]), int(dn)]
                           for t in trechos_do_ramal(d)]
        grupo.ext = dict(grupo.ext)
        grupo.ext[KEY] = novo
        mesh = _por_tubo(novo.get("nos") or [], sis, int(dn),
                         trechos_do_ramal(novo))
        if mesh.faces:
            grupo.mesh = mesh
        # remove as peças/registros/luvas DESTE ramal
        for g in list(sc.groups):
            e = getattr(g, "ext", None)
            if not (isinstance(e, dict) and isinstance(e.get(KEY), dict)):
                continue
            x = e[KEY]
            dono = []
            if "peca" in x:
                dono = x["peca"].get("ramais") or []
            elif "registro" in x:
                dono = [x["registro"].get("ramal")]
            elif "luva" in x:
                dono = [x["luva"].get("ramal")]
            if ramal in dono:
                sc.groups.remove(g)

    # recria as peças de todas as juntas (as do ramal já saíram)
    _criar_pecas(sc, propor_juntas(sc, ignorar_inventario=True))

    # recria os registros (com luvas) no novo DN
    for r in registros:
        no = tuple(r.get("no") or (0, 0, 0))
        direcao = QVector3D(*r.get("dir") or (1, 0, 0))
        tipo = r.get("tipo") or "esfera"
        lado = int(r.get("lado") or 0)
        acab = bool(r.get("acabamento"))
        fix = r.get("fixacao") or "soldavel"
        rotulo = f"{nome_registro(tipo)} DN{dn}"
        g = Group(gerar_registro(tipo, no, direcao, dn, lado,
                                 acabamento=acab, fixacao=fix),
                  name=f"{rotulo} · {ramal}")
        g.ext = {KEY: {"registro": {
            "tipo": tipo, "dn": dn, "no": list(no), "lado": lado,
            "acabamento": acab, "fixacao": fix,
            "acessorios": list(LUVA_REGISTRO),
            "dir": [direcao.x(), direcao.y(), direcao.z()],
            "ramal": ramal, "versao": 2}}}
        try:
            g.layer = _garantir_camada_ramal(sc, sis, ramal)
        except Exception:  # noqa: BLE001
            pass
        try:
            g.material = {"color": _cor(sis)[:3], "opacity": 1.0}
        except Exception:  # noqa: BLE001
            pass
        sc.groups.append(g)
        feitos.append(g)
        # as duas luvas do registro
        L_reg = _comprimento_registro(tipo, dn)
        for i, cod in enumerate(LUVA_REGISTRO):
            lado_s = -1.0 if i == 0 else 1.0
            centro = QVector3D(*no) + direcao * (lado_s * (L_reg / 2.0 + 0.02))
            lg = Group(gerar_luva_registro(cod, centro, direcao, dn),
                       name=f"{nome_luva(cod)} · {ramal}")
            lg.ext = {KEY: {"luva": {"codigo": cod, "dn": dn, "no": list(no),
                                     "registro": rotulo, "ramal": ramal,
                                     "versao": 1}}}
            try:
                lg.layer = _garantir_camada_ramal(sc, sis, ramal)
            except Exception:  # noqa: BLE001
                pass
            try:
                lg.material = {"color": _cor(sis)[:3], "opacity": 1.0}
            except Exception:  # noqa: BLE001
                pass
            if pai is not None:
                try:
                    pai.children.append(lg)
                except Exception:  # noqa: BLE001
                    sc.groups.append(lg)
            else:
                sc.groups.append(lg)
            feitos.append(lg)
    return feitos


def materializar_juntas(viewport, juntas) -> list:
    """Cria as peças confirmadas no documento. UMA etapa de desfazer.

    Cada peça vira um grupo próprio («Tê DN100 · Ramal 2»), na camada do
    ramal, com ``IfcPipeFitting`` e os dados comerciais em ``group.ext``.
    A junta correspondente é marcada no ramal para não ser proposta de novo.
    """
    from core.history import SnapshotImport

    feitos: list = []

    def mutate(sc):
        feitos.extend(_criar_pecas(sc, juntas))

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    if feitos:
        _flash(vp, tr("m_pecas_criadas", n=len(feitos)))
    else:
        _flash(vp, tr("m_nenhuma_peca"))
    return feitos


def alternativas_da_peca(tipo, dn, dn_j=None, sistema=None, catalogo=None,
                         fixacao=None):
    """As peças que podem substituir ``tipo`` no mesmo ponto.

    Duas famílias de alternativa:

    * **outra família, mesmo ângulo** — joelho 90 ↔ curva 90, joelho 45 ↔
      curva 45, tê ↔ Y;
    * **mesma peça, outra fixação** — soldável ↔ soldável+rosca (para o fim
      da tubulação).

    Devolve os itens do catálogo que existem naquela bitola.
    """
    itens = CATALOGO if catalogo is None else catalogo
    saida = []

    def serve(p, outro):
        if p.get("tipo") != outro:
            return False
        if dn not in (p.get("dn") or []):
            return False
        if dn_j is not None and p.get("dn_j") not in (None, dn_j):
            return False
        if sistema and sistema not in (p.get("sistema") or []):
            return False
        return True

    for outro in EQUIVALENCIAS.get(tipo, []):
        saida += [p for p in itens if serve(p, outro)]
    for p in itens:
        if serve(p, tipo) and p.get("fixacao") != fixacao:
            saida.append(p)
    return saida


def trocar_peca(viewport, grupo, novo_tipo, item=None) -> dict | None:
    """Troca a peça de um grupo por outra, no MESMO ponto. 1 undo step.

    É o que o botão «Alternativas» usa: o grupo selecionado sai, a peça nova
    entra com o mesmo nó, os vizinhos, a COR e a CAMADA do ramal. O tubo
    recua de novo (o T da peça nova pode ser outro).
    """
    from core.history import SnapshotImport
    from core.group import Group

    ext = getattr(grupo, "ext", None)
    d = (ext or {}).get(KEY, {}).get("peca") if isinstance(ext, dict) else None
    if not d:
        return None
    if item is None:
        item = next((p for p in CATALOGO if p.get("tipo") == novo_tipo
                     and (d.get("dn") in (p.get("dn") or []))), None)
    if item is None:
        return None
    novo_tipo = item.get("tipo", novo_tipo)
    no = tuple(d["no"])
    viz = [tuple(v) for v in (d.get("vizinhos") or [])]
    dns = list(d.get("dns") or [d.get("dn")] * len(viz))
    if len(viz) < 2:
        return None
    novo: dict = {}

    def _pai_de(x, sc):
        """O grupo RAMAL que contém a peça (ela é FILHA, não está na raiz)."""
        alvo = set(x.get("ramais") or [])
        if not alvo:
            return None
        for x_ in sc.groups:
            e = getattr(x_, "ext", None)
            if not (isinstance(e, dict) and isinstance(e.get(KEY), dict)):
                continue
            dd = e[KEY]
            if "peca" in dd or "registro" in dd or "luva" in dd:
                continue
            if (dd.get("ramal") or x_.name) in alvo:
                return x_
        return None

    def mutate(sc):
        # A peça nova herda a COR e a CAMADA da peça que sai: sem isto a
        # troca caía no azul da água fria (AF), porque o dado da peça não
        # guardava o sistema.
        cor_original = getattr(grupo, "material", None)
        camada_original = getattr(grupo, "layer", None)
        # A peça está DENTRO do ramal: remover de sc.groups não tira nada
        # (ele não está lá) e a antiga ficava junto com a nova.
        pai = _pai_de(d, sc)
        removida = False
        if pai is not None:
            kids = list(getattr(pai, "children", None) or [])
            # remove por POSIÇÃO E PONTO (o nó): comparar identidade de
            # objeto falha porque o IngeTrazo devolve cópias na leitura
            no_alvo = _chave(tuple(d.get("no") or (0, 0, 0)))
            sobram = []
            for c in kids:
                ec = getattr(c, "ext", None)
                mesmo = False
                if isinstance(ec, dict) and isinstance(ec.get(KEY), dict):
                    pc = ec[KEY].get("peca")
                    if pc:
                        mesmo = (_chave(tuple(pc.get("no") or (0, 0, 0)))
                                 == no_alvo
                                 and pc.get("tipo") == d.get("tipo"))
                if mesmo and not removida:
                    removida = True
                    continue
                sobram.append(c)
            if removida:
                try:
                    pai.children = sobram
                except Exception:  # noqa: BLE001
                    pass
        if not removida:
            for g_ in list(sc.groups):
                if grupo in list(getattr(g_, "children", None) or []):
                    g_.children = [c for c in g_.children if c is not grupo]
                    removida = True
            if grupo in list(sc.groups):
                sc.groups.remove(grupo)
        mesh = gerar_peca(novo_tipo, no, viz, dns, item.get("fixacao", "soldavel"))
        if not mesh.faces:
            return
        rotulo = f"{nome_peca(novo_tipo)} DN{d.get('dn')}"
        g = Group(mesh, name=f"{rotulo} · {', '.join(d.get('ramais') or [])}")
        g.ext = {KEY: {"peca": {
            "tipo": novo_tipo, "codigo": item["codigo"],
            "dn": d.get("dn"), "dn_j": d.get("dn_j"),
            "no": list(no), "ramais": d.get("ramais") or [],
            "vizinhos": [list(v) for v in viz], "dns": dns,
            "sistema": d.get("sistema") or "AF",
            "fixacao": item.get("fixacao"), "preco": item.get("preco"),
            "norma": item.get("norma"), "origem": "manual", "versao": 2}}}
        try:
            if cor_original:
                g.material = dict(cor_original)
            else:
                g.material = {"color": _cor(d.get("sistema") or "AF")[:3],
                              "opacity": 1.0}
        except Exception:  # noqa: BLE001
            pass
        try:
            if camada_original:
                g.layer = camada_original
        except Exception:  # noqa: BLE001
            pass
        try:
            g.ifc = {"class": "IfcPipeFitting", "name": rotulo}
        except Exception:  # noqa: BLE001
            pass
        pai_novo = _pai_de(d, sc)
        if pai_novo is not None:
            try:
                pai_novo.children.append(g)
            except Exception:  # noqa: BLE001
                sc.groups.append(g)
        else:
            sc.groups.append(g)
        novo["g"] = g
        regerar_tubos(sc)

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    g = novo.get("g")
    if g is not None:
        _flash(vp, tr("m_peca_trocada", nome=nome_peca(novo_tipo)))
    return g


def inserir_registro(viewport, grupo, ponto, tipo, dn=None, lado: int = 0,
                     acabamento: bool = False, fixacao: str = "soldavel") -> dict | None:
    """Insere um REGISTRO no meio de um ramal. UMA etapa de desfazer.

    O registro é INLINE: ele interrompe a tubulação. Por isso o trecho é
    PARTIDO no ponto escolhido (o eixo continua sendo o dado, agora com um
    nó a mais) e o tubo recua meia peça de cada lado.

    ``ponto`` é o clique do usuário; o ponto exato é a projeção dele sobre o
    trecho mais próximo (até 15 cm).
    """
    import math

    from core.group import Group
    from core.history import SnapshotImport

    ext = getattr(grupo, "ext", None)
    d = ext.get(KEY) if isinstance(ext, dict) else None
    if not isinstance(d, dict):
        return None
    trechos = trechos_do_ramal(d)
    alvo = None
    for t in trechos:
        a, b = t["a"], t["b"]
        v = [b[i] - a[i] for i in range(3)]
        L2 = sum(x * x for x in v)
        if L2 < 1e-12:
            continue
        w = [ponto[i] - a[i] for i in range(3)]
        s = sum(w[i] * v[i] for i in range(3)) / L2
        if -1e-6 <= s <= 1.0 + 1e-6:
            proj = tuple(a[i] + v[i] * s for i in range(3))
            if math.dist(proj, tuple(ponto)) <= 0.15:
                alvo = (t, proj)
                break
    if alvo is None:
        return None
    t, p = alvo
    dn_reg = int(dn or t.get("dn") or d.get("dn") or 25)
    novos = []
    for x in trechos:
        if x is t:
            novos.append({"a": tuple(x["a"]), "b": tuple(p), "dn": x["dn"]})
            novos.append({"a": tuple(p), "b": tuple(x["b"]), "dn": dn_reg})
        else:
            novos.append({"a": tuple(x["a"]), "b": tuple(x["b"]),
                          "dn": x["dn"]})
    direcao = _un(QVector3D(*t["b"]) - QVector3D(*t["a"]))
    novo: dict = {}
    feitos: list = []

    def mutate(sc):
        # NÃO mutar o dict antigo: o SnapshotImport desfaz a composição do
        # documento, não o conteúdo de um dict que ele não criou. Criar um
        # dict novo e Atribuir g.ext é o que faz o Ctrl+Z devolver o dado.
        novo_ext = dict(d)
        novo_ext["trechos"] = [[list(x["a"]), list(x["b"]), x["dn"]]
                               for x in novos]
        novo_ext["registros"] = list(d.get("registros") or []) + [{
            "tipo": tipo, "dn": dn_reg, "no": list(p), "lado": int(lado),
            "dir": [direcao.x(), direcao.y(), direcao.z()],
            "versao": 1}]
        grupo.ext = {KEY: novo_ext}
        # refaz o ramal com o vão do registro
        mesh = _por_tubo(d.get("nos") or [], d.get("sistema") or "AF",
                         int(d.get("dn") or dn_reg), novos,
                         _cortes_do_inventario(sc))
        if mesh.faces:
            grupo.mesh = mesh
        rotulo = f"{nome_registro(tipo)} DN{dn_reg}"
        g = Group(gerar_registro(tipo, p, direcao, dn_reg, int(lado),
                             acabamento=acabamento, fixacao=fixacao),
                  name=f"{rotulo} · {d.get('ramal') or grupo.name}")
        g.ext = {KEY: {"registro": {
            "tipo": tipo, "dn": dn_reg, "no": list(p), "lado": int(lado),
            "acabamento": bool(acabamento), "fixacao": fixacao,
            "acessorios": list(LUVA_REGISTRO),
            "dir": [direcao.x(), direcao.y(), direcao.z()],
            "ramal": d.get("ramal"), "versao": 2}}}
        try:
            g.material = dict(grupo.material or {})
        except Exception:  # noqa: BLE001
            pass
        try:
            g.layer = grupo.layer
        except Exception:  # noqa: BLE001
            pass
        try:
            g.ifc = {"class": "IfcValve", "name": rotulo}
        except Exception:  # noqa: BLE001
            pass
        # O registro entra DENTRO do grupo do ramal (como as peças).
        pai = grupo
        if pai is not None:
            try:
                pai.children.append(g)
            except Exception:  # noqa: BLE001
                sc.groups.append(g)
        else:
            sc.groups.append(g)
        feitos.append(g)
        # As duas luvas que acompanham o registro entram no inventário.
        L_reg = _comprimento_registro(tipo, dn_reg)
        for i, cod in enumerate(LUVA_REGISTRO):
            lado_s = -1.0 if i == 0 else 1.0
            centro = QVector3D(*p) + direcao * (lado_s * (L_reg / 2.0 + 0.02))
            lg = Group(gerar_luva_registro(cod, centro, direcao, dn_reg),
                       name=f"{nome_luva(cod)} · {d.get('ramal') or grupo.name}")
            lg.ext = {KEY: {"luva": {
                "codigo": cod, "dn": dn_reg, "no": list(p),
                "registro": rotulo, "ramal": d.get("ramal"), "versao": 1}}}
            try:
                lg.material = dict(grupo.material or {})
            except Exception:  # noqa: BLE001
                pass
            try:
                lg.layer = grupo.layer
            except Exception:  # noqa: BLE001
                pass
            if pai is not None:
                try:
                    pai.children.append(lg)
                except Exception:  # noqa: BLE001
                    sc.groups.append(lg)
            else:
                sc.groups.append(lg)
            feitos.append(lg)
        novo["g"] = g

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    g = novo.get("g")
    if g is not None:
        _flash(vp, tr("m_registro_inserido", tipo=nome_registro(tipo), dn=dn_reg))
    return g


def regenerar_pecas(viewport) -> list:
    """Apaga as peças materializadas e as REFAZ. UMA etapa de desfazer.

    É o botão de «regerar» depois de mudar o catálogo ou a geometria: as
    peças velhas saem, as novas entram, o tubo recua de novo. Os grupos de
    referência do usuário (que não têm ``ext.hidraulica.peca``) ficam intactos.
    """
    from core.history import SnapshotImport

    juntas = propor_juntas(viewport.scene, ignorar_inventario=True)
    feitos: list = []

    def mutate(sc):
        # apaga as peças/luvas em QUALQUER nível (elas ficam como filhas
        # do grupo do ramal depois da mudança)
        def _limpa(grupos, prof=0):
            for g in list(grupos):
                ext = getattr(g, "ext", None)
                if (isinstance(ext, dict) and isinstance(ext.get(KEY), dict)
                        and (ext[KEY].get("peca") or ext[KEY].get("luva"))):
                    try:
                        grupos.remove(g)
                    except ValueError:
                        pass
                    continue
                if prof < 6:
                    _limpa(list(getattr(g, "children", None) or []), prof + 1)
        _limpa(sc.groups)
        feitos.extend(_criar_pecas(sc, juntas))

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    _flash(vp, tr("m_pecas_refeitas", n=len(feitos)))
    return feitos
    return feitos


# ---------------------------------------------------------------------------
# Ferramenta: traçar o eixo
# ---------------------------------------------------------------------------

class _Estado:
    """O que o usuário está desenhando AGORA (fora do documento).

    Estado de CLASSE, não de instância: o painel e a ferramenta precisam ver
    os mesmos valores mesmo que o usuário troque de ferramenta e volte. Não
    é dado do documento — isso vive em ``group.ext``.
    """

    sistema: str = "AF"
    dn: int = 25
    #: Tipo de registro (válvula) que a ferramenta «Inserir registro» usa.
    registro_tipo: str = "esfera"
    #: Lado da manopla (0..3), em passos de 90° ao redor do eixo.
    registro_lado: int = 0
    #: Acabamento (gaveta/pressão) e fixação (esfera).
    registro_acabamento: bool = False
    registro_fixacao: str = "soldavel"
    #: Ponto do cursor para a prévia da manopla (fora do documento).
    registro_hover = None
    nos: list = []          # lista de (x, y, z) do eixo em curso
    #: O que o viewport lê como "no meio de um trecho" (ver a propriedade
    #: ``start_point`` da ferramenta): existe entre o 1º clique e a
    #: confirmação do trecho. É ele que segura o travamento das setas para
    #: UM trecho só.
    #: GUARDAR SEMPRE ``QVector3D`` — uma tupla trava o aplicativo.
    start_point = None
    #: Nome do ramal em construção (preenchido quando o eixo começa e usado
    #: para nomear o grupo criado no fim).
    ramal: str | None = None


def _painel_atual():
    return getattr(_Estado, "painel", None)


class TraçarEixoTool(Tool):
    """Traça o eixo de um ramal click a click; duplo clique (ou Esc) fecha."""

    name = "Desenhar eixo de tubulação"
    shortcut = None
    description = (
        "Traça o eixo de um ramal de tubulação ponto a ponto; Enter ou "
        "clique duplo cria o tubo.")
    uses_snap = True
    vcb_label = "Comprimento"
    # A ferramenta participa da inferência de eixos do viewport, como a Line:
    # é o que faz as setas travarem X/Y/Z e o ímã de 3° alinhar o traçado.
    axis_source = True

    # ---- O QUE ``_tool_busy`` OLHA ---------------------------------------
    # O viewport decide "há operação em curso?" lendo ESTES nomes de
    # atributo. Declaramos todos explicitamente em ``None`` para que a
    # resposta seja sempre previsível — sem ``getattr`` com fallback, sem
    # atributo faltando que mude o comportamento entre versões.
    # ``start_point`` é propriedade (abaixo); os outros ficam sempre None.
    grab = None
    dragging = None
    _drag = None
    _stroke = None
    nodes = None

    # ---- ESTADO QUE O VIEWPORT LÊ ----------------------------------------
    # O viewport não conhece ``_Estado.nos``; para ele uma ferramenta em curso
    # é a que tem ``start_point``. O que o viewport chama de "ocupada" é
    # ``_tool_busy``: uma lista FIXA de nomes de atributo. Não há gancho para
    # dizer "terminei" — mas há para dizer "estou no meio".
    #
    # ``start_point`` é **no meio de um trecho**: existe SÓ enquanto o usuário
    # escolheu o primeiro ponto e ainda não confirmou o segundo. Nasce no
    # clique e morre em cada novo ponto, no Enter, no Esc e em cada valor
    # digitado. Assim o travamento das setas vale para UM trecho — a regra do
    # IngeTrazo — e o campo de medida responde a todas as medidas.
    #
    # IMPORTANTE: o valor tem de ser um ``QVector3D``, não uma tupla.
    # O viewport faz aritmética de vetor com ele (``snap.point - start_point``
    # no ímã de eixo e no Shift). Uma tupla levanta
    # ``NotImplementedError: reverse operator not implemented`` e **trava o
    # aplicativo** no primeiro ponto — foi exatamente o congelamento relatado
    # na v0.4.
    @property
    def start_point(self):
        sp = _Estado.start_point
        if sp is None:
            return None
        if isinstance(sp, QVector3D):
            return sp
        try:
            return QVector3D(float(sp[0]), float(sp[1]), float(sp[2]))
        except Exception:  # noqa: BLE001 — valor estragado: trata como livre
            return None

    @start_point.setter
    def start_point(self, value) -> None:
        if value is None:
            _Estado.start_point = None
            return
        if isinstance(value, QVector3D):
            _Estado.start_point = QVector3D(value)
            return
        try:
            _Estado.start_point = QVector3D(float(value[0]), float(value[1]),
                                            float(value[2]))
        except Exception:  # noqa: BLE001
            _Estado.start_point = None

    #: Quando True, o eixo é TRAÇADO SOBRE UMA LINHA EXISTENTE: o clique
    #: escolhe o primeiro ponto (com snap) e o IngeTrazo já resolve os demais
    #: pontos da linha; a ferramenta só os acumula. Modo novo, pedido porque
    #: traçar à mão respeitando seta e medida é difícil na prática — um
    #: ramal quase sempre segue um caminho que já está desenhado.
    seguir_linha = False

    def on_activate(self, viewport) -> None:
        _Estado.nos = []
        _Estado.start_point = None
        self._ultimo_hover = None
        p = _painel_atual()
        if p is not None:
            if self.seguir_linha:
                p.mostrar_dica(
                    tr("m_mire_linha"))
            else:
                p.mostrar_dica(tr("m_clique_pontos"))
        modo = ("sobre a linha" if self.seguir_linha else "livre")
        _flash(viewport, tr("m_eixo_inicio", sis=nome_sistema(_Estado.sistema), dn=_Estado.dn))

    def on_deactivate(self, viewport) -> None:
        _Estado.nos = []
        _Estado.start_point = None

    def on_click(self, ctx: ToolContext) -> None:
        p = ctx.world
        no = (p.x(), p.y(), p.z())
        if _Estado.nos and (QVector3D(*_Estado.nos[-1]) - p).length() < 1e-6:
            return
        # MODO «SOBRE A LINHA»: o clique NÃO é um ponto solto — ele escolhe
        # uma linha já desenhada, e o eixo passa a ser o caminho dela. É o
        # que respeita os pontos de snap (o IngeTrazo já os resolveu ao
        # entregar ``ctx.world``): o usuário mira na ponta, no meio ou no
        # cruzamento, e a tubulação segue a geometria que já existe.
        if self.seguir_linha:
            caminho = _caminho_na_linha(ctx.viewport, p, _Estado.nos)
            if caminho:
                _Estado.nos.extend(caminho)
                self.start_point = None
                n = len(_Estado.nos)
                comp = comprimento_eixo(_Estado.nos)
                _flash(ctx.viewport,
                       tr("m_seguindo_linha", n=n, comp=f"{comp:.2f}"))
                self._hint(ctx.viewport)
                ctx.viewport.update()
                return
            # Nada sob o cursor: cai no comportamento livre, para o usuário
            # não ficar preso sem desenhar.
            _flash(ctx.viewport, tr("m_sem_linha_cursor"))
        _Estado.nos.append(no)
        # Um ponto ACABOU de ser escolhido e o próximo trecho começa aqui:
        # o viewport segura o travamento das setas para este trecho. Ele o
        # solta no clique seguinte (quando este trecho se confirmar), que é
        # a regra do IngeTrazo.
        #
        # QVector3D, não tupla: o viewport faz aritmética de vetor com este
        # valor (ímã de eixo, Shift) e uma tupla trava o app (ver a
        # propriedade ``start_point``).
        self.start_point = QVector3D(no[0], no[1], no[2])
        self._hint(ctx.viewport)
        ctx.viewport.update()

    def on_hover(self, ctx: ToolContext) -> None:
        self._ultimo_hover = QVector3D(ctx.world)
        if _Estado.nos:
            ctx.viewport.update()

    def on_double_click(self, ctx: ToolContext) -> None:
        # fecha o eixo com o ponto já registrado pelo primeiro click
        self._finalizar(ctx.viewport)
        self.on_activate(ctx.viewport)

    def on_cancel(self, viewport) -> None:
        _Estado.nos = []
        _Estado.start_point = None
        self._hint(viewport)
        viewport.update()

    def on_key(self, viewport, key, modifiers) -> bool:
        """Só o Enter/Enter numérico é nosso.

        Todo o resto precisa cair para o viewport, que é quem trata as setas
        (``axis_lock``: Direita = X, Esquerda = Y, Cima = Z), o Shift, o Alt e
        o Esc. Consumir a tecla aqui tirava essas capacidades da ferramenta —
        a mesma sensação que a ferramenta Linha do IngeTrazo, que só existe
        porque o viewport recebe essas teclas.
        """
        try:
            from PySide6.QtCore import Qt as _Qt
            if int(key) in (int(_Qt.Key_Return), int(_Qt.Key_Enter)):
                self._finalizar(viewport)
                self.on_activate(viewport)
                return True
        except Exception:  # noqa: BLE001 — o host decide
            pass
        return False



    def on_value(self, viewport, value) -> bool:
        """O campo de medida — o mesmo papel do campo da ferramenta Linha.

        Aceita três formas, igual à linha do IngeTrazo:

        - ``float``: um comprimento ao longo da direção atual (do último
          trecho; no primeiro ponto, a direção do cursor). Negativo desenha
          no sentido contrário;
        - tupla de 3: o deslocamento ``dx;dy;dz`` a partir do último ponto
          — ``3;4;0`` anda 3 em X, 4 em Y e 0 em Z. É a forma que dispensa
          o mouse: serve para lançar o eixo por coordenadas;
        - qualquer um dos dois depois do primeiro ponto, sem precisar de um
          trecho anterior.

        Com a direção travada por seta (X/Y/Z), o viewport já entrega o
        ponto do cursor sobre o eixo, então digitar o comprimento anda
        exatamente naquele eixo.
        """
        if not _Estado.nos:
            return False
        a = QVector3D(*_Estado.nos[-1])

        # --- deslocamento dx;dy;dz
        if isinstance(value, (tuple, list)):
            if len(value) != 3:
                return False
            try:
                dx, dy, dz = (float(c) for c in value)
            except (TypeError, ValueError):
                return False
            b = QVector3D(a.x() + dx, a.y() + dy, a.z() + dz)
            if (b - a).length() < 1e-9:
                return False
            _Estado.nos.append((b.x(), b.y(), b.z()))
            _Estado.start_point = None      # trecho confirmado
            _flash(viewport, tr("m_deslocamento", x=f"{dx:.3f}", y=f"{dy:.3f}", z=f"{dz:.3f}"))
            self._hint(viewport)
            viewport.update()
            return True

        if not isinstance(value, (int, float)) or abs(float(value)) < 1e-9:
            return False
        valor = float(value)

        # --- comprimento ao longo da direção atual
        if len(_Estado.nos) >= 2:
            direcao = a - QVector3D(*_Estado.nos[-2])
        else:
            # primeiro ponto: usa a direção do cursor (ou o X, se não houver)
            h = getattr(self, "_ultimo_hover", None)
            direcao = (h - a) if h is not None else QVector3D(1, 0, 0)
        if direcao.length() < 1e-9:
            return False
        b = a + direcao.normalized() * valor
        _Estado.nos.append((b.x(), b.y(), b.z()))
        _Estado.start_point = None          # trecho confirmado
        _flash(viewport, tr("m_comprimento", v=f"{valor:.3f}"))
        self._hint(viewport)
        viewport.update()
        return True

    def rubber_band_lines(self):
        """O que aparece na tela enquanto se desenha.

        São DUAS coisas, de propósito:

        - o que já foi clicado (todos os trechos do eixo em curso), para o
          usuário ver o caminho que construiu — antes só o último ponto
          existia como referência;
        - o trecho elástico do último ponto até o cursor, que ainda não foi
          confirmado.

        Ambas somem juntas ao fechar ou cancelar, então continuam sendo
        prévia: a linha gravada de verdade é a do tubo criado.
        """
        if not _Estado.nos:
            return []
        linhas = []
        # o caminho já percorrido
        for a, b in zip(_Estado.nos, _Estado.nos[1:]):
            linhas.append((QVector3D(*a), QVector3D(*b)))
        # o trecho elástico até o cursor
        h = getattr(self, "_ultimo_hover", None)
        if h is not None:
            fim = QVector3D(*_Estado.nos[-1])
            if (h - fim).length() > 1e-9:
                linhas.append((fim, h))
        return linhas

    def preview_faces(self):
        """Sem sólido durante o traçado: as linhas bastam e o tubo é criado
        só no fim, numa etapa de desfazer."""
        return []

    def _hint(self, viewport) -> None:
        n = len(_Estado.nos)
        if n == 0:
            _flash(viewport, tr("m_ponto1"))
        elif n == 1:
            _flash(viewport, tr("m_ponto2"))
        else:
            comp = comprimento_eixo(_Estado.nos)
            _flash(viewport, tr("m_pontos", n=n, comp=f"{comp:.2f}"))

    def _finalizar(self, viewport) -> None:
        nos = list(_Estado.nos)
        if len(nos) < 2:
            _flash(viewport, tr("m_eixo_curto"))
            return
        # Cria direto no viewport: funciona com ou sem painel aberto (a
        # ferramenta também está no menu Extensions, sem painel por perto).
        criar_tubo(viewport, nos, _Estado.sistema, _Estado.dn)
        p = _painel_atual()
        if p is not None:
            p.refresh()
        _Estado.nos = []
        _Estado.start_point = None


# ---------------------------------------------------------------------------
# Lista de materiais (schedule) — JSON/CSV para o orçamento
# ---------------------------------------------------------------------------

#: Sistemas, para o relatório.
SISTEMAS_NOME = {k: v["nome"] for k, v in SISTEMAS.items()}

#: Preço do TUBO por DN e sistema (R$/m). O tubo não é conexão: fica fora
#: do CATALOGO de peças, mas precisa de preço para o orçamento fechar.
PRECO_TUBO = {
    ("AF", 20): 6.40, ("AF", 25): 8.90, ("AF", 32): 12.40, ("AF", 40): 17.20,
    ("AF", 50): 24.80, ("AF", 60): 34.50,
    ("AQ", 20): 8.20, ("AQ", 25): 11.60, ("AQ", 32): 15.90, ("AQ", 40): 21.40,
    ("AQ", 50): 29.70, ("AQ", 60): 40.20,
    ("EG", 40): 14.60, ("EG", 50): 19.80, ("EG", 75): 38.50,
    ("EG", 100): 62.00, ("EG", 150): 138.00,
    ("PL", 40): 14.60, ("PL", 50): 19.80, ("PL", 75): 38.50,
    ("PL", 100): 62.00, ("PL", 150): 138.00,
}

#: Preço das CAIXAS (caixa, corpo, tampa), por código, em R$ a unidade.
#:
#: ATENÇÃO: são ESTIMATIVAS de mercado para o orçamento fechar — não há
#: composição pública do SINAPI para estas bitolas. A origem fica marcada
#: como «estimativa» no item, e o usuário deve sobrepor a cotação dele
#: (a planilha de preços do HTML existe para isso).
#: A tampa é vendida à parte na peça real: o preço aqui inclui o conjunto
#: caixa + tampa/grelha, que é como o material aparece na obra.
PRECO_CAIXA = {
    "caixa-sifonada-100x100x50": (48.00, "estimativa"),
    "caixa-sifonada-100x150x50": (62.00, "estimativa"),
    "caixa-sifonada-150x150x50": (78.00, "estimativa"),
    "caixa-sifonada-150x185x75": (98.00, "estimativa"),
    "caixa-sifonada-250x172x50": (165.00, "estimativa"),
    "caixa-sifonada-250x230x75": (198.00, "estimativa"),
    "caixa-sifonada_giravel-100x140x50": (86.00, "estimativa"),
    "caixa-sifonada_giravel-150x170x75": (138.00, "estimativa"),
    "caixa-gordura-388x415x567": (420.00, "estimativa"),
    "caixa-inspecao-388x458x249": (310.00, "estimativa"),
}

#: Preço dos REGISTROS por tipo e DN, em R$ a unidade.
#:
#: O código gerado na lista é ``registro-<tipo>`` (sem o DN), então a
#: tabela é indexada por (tipo, dn) — o mesmo tipo em DN diferente tem
#: preço diferente.
#:
#: **Origem: estimativa de mercado.** Não há composição SINAPI para estes
#: itens no acervo deste projeto; o valor sai marcado «estimativa» para o
#: usuário sobrepor a cotação dele na planilha de preços do HTML.
PRECO_REGISTRO = {
    # registro de esfera soldável, PVC marrom (AF/AQ)
    ("esfera", 20): 34.00, ("esfera", 25): 42.00, ("esfera", 32): 58.00,
    ("esfera", 40): 82.00, ("esfera", 50): 118.00, ("esfera", 60): 165.00,
    # registro de gaveta com acabamento (AF/AQ)
    ("gaveta", 20): 48.00, ("gaveta", 25): 58.00, ("gaveta", 32): 78.00,
    ("gaveta", 40): 105.00, ("gaveta", 50): 148.00, ("gaveta", 60): 198.00,
    # registro de pressão com acabamento (AF/AQ) — o mais caro dos três
    ("pressao", 20): 62.00, ("pressao", 25): 75.00, ("pressao", 32): 98.00,
    ("pressao", 40): 132.00, ("pressao", 50): 178.00, ("pressao", 60): 235.00,
}

#: Barras comerciais de tubo (metros) e o seu peso/metro aproximado (kg/m).
BARRA_LEN = 6.0
PESO_TUBO_KGM = {20: 0.17, 25: 0.26, 32: 0.41, 40: 0.63,
                 50: 0.95, 60: 1.35, 75: 1.95, 85: 2.45,
                 100: 3.30, 110: 3.85, 150: 6.80}


def _todos_os_grupos(scene):
    """Todos os grupos, em qualquer nível (peças ficam dentro do ramal)."""
    def anda(gs, prof=0):
        for g in gs:
            yield g
            if prof < 6:
                yield from anda(getattr(g, "children", None) or [], prof + 1)
    try:
        raiz = list(scene.groups)
    except Exception:  # noqa: BLE001
        return
    yield from anda(raiz)


def lista_de_materiais(scene, obra: str = "") -> dict:
    """O SCHEDULE da instalação: tubos, peças, registros e luvas.

    É o dado que alimenta o orçamento e o HTML. Separado por sistema, por
    DN e por ramal — os três cortes que o orçamentista usa.

    Regras:
    - comprimento de tubo vem do EIXO (`trechos`), nunca da malha;
    - peça/registro/luva conta 1 un cada, com o código comercial;
    - quantidade que não se mede é AUSENTE, nunca zero inventado.
    """
    tubos: dict = {}      # (sis, dn) -> m
    por_ramal: dict = {}  # ramal -> {sis, dn, tubo_m, pecas: {cod: qtd}}
    pecas: dict = {}      # (codigo, tipo, nome, dn, sis) -> qtd
    avisos: list = []

    for g in _todos_os_grupos(scene):
        e = getattr(g, "ext", None)
        if not (isinstance(e, dict) and isinstance(e.get(KEY), dict)):
            continue
        d = e[KEY]
        if "peca" in d:
            p = d["peca"]
            sis = p.get("sistema") or "?"
            k = (p.get("codigo") or p.get("tipo"), p.get("tipo"),
                 nome_peca(p.get("tipo")),
                 int(p.get("dn") or 0), sis)
            pecas[k] = pecas.get(k, 0) + 1
            r = (p.get("ramais") or ["?"])[0]
            pr = por_ramal.setdefault(r, {"sistema": sis, "dn": int(p.get("dn") or 0),
                                          "tubo_m": 0.0, "pecas": {}})
            pr["pecas"][p.get("codigo") or p.get("tipo")] = \
                pr["pecas"].get(p.get("codigo") or p.get("tipo"), 0) + 1
        elif "registro" in d:
            r = d["registro"]
            sis = "?"
            ramal = r.get("ramal") or "?"
            for gg in scene.groups:
                ee = getattr(gg, "ext", None)
                if (isinstance(ee, dict) and isinstance(ee.get(KEY), dict)
                        and ee[KEY].get("ramal") == ramal):
                    sis = ee[KEY].get("sistema") or "?"
                    break
            nome = nome_registro(r.get("tipo"))
            k = (f"registro-{r.get('tipo')}", "registro", nome,
                 int(r.get("dn") or 0), sis)
            pecas[k] = pecas.get(k, 0) + 1
            pr = por_ramal.setdefault(ramal, {"sistema": sis,
                                              "dn": int(r.get("dn") or 0),
                                              "tubo_m": 0.0, "pecas": {}})
            pr["pecas"][f"registro-{r.get('tipo')}"] = \
                pr["pecas"].get(f"registro-{r.get('tipo')}", 0) + 1
            for cod in (r.get("acessorios") or []):
                nome_l = LUVA_NOMES.get(cod, cod)
                kl = (cod, "luva", nome_l, int(r.get("dn") or 0), sis)
                pecas[kl] = pecas.get(kl, 0) + 1
                pr["pecas"][cod] = pr["pecas"].get(cod, 0) + 1
        elif "caixa" in d:
            # a CAIXA entra na lista como unidade, com a bitola e as cotas
            cx = d["caixa"]
            bit = str(cx.get("bitola") or "?")
            tp = str(cx.get("tipo") or "sifonada")
            nome = nome_caixa(tp)
            cod = f"caixa-{tp}-{bit}"
            # O DN da caixa é o da SAÍDA: não é uma conexão de linha, mas é
            # o diâmetro que a liga ao resto da instalação — e é o que a
            # tabela chama de DN1 (100 na gordura, 100 na inspeção).
            dn_cx = int(float((cx.get("cotas") or {}).get("D2") or 0))
            k = (cod, "caixa", nome, dn_cx, "EG")
            pecas[k] = pecas.get(k, 0) + 1
            r = (cx.get("ramais") or ["?"])[0]
            pr = por_ramal.setdefault(r, {"sistema": "EG", "dn": dn_cx,
                                          "tubo_m": 0.0, "pecas": {}})
            pr["pecas"][cod] = pr["pecas"].get(cod, 0) + 1
        elif "transposicao" in d:
            # a curva de transposição entra na lista pelo mesmo caminho das
            # conexões: código do catálogo, quantidade e preço
            tp = d["transposicao"]
            dn_t = int(tp.get("dn") or 0)
            ramal = tp.get("ramal") or "?"
            sis = "AF"
            for gg in scene.groups:
                ee = getattr(gg, "ext", None)
                if (isinstance(ee, dict) and isinstance(ee.get(KEY), dict)
                        and ee[KEY].get("ramal") == ramal):
                    sis = ee[KEY].get("sistema") or "AF"
                    break
            cod = next((p["codigo"] for p in CATALOGO
                        if p.get("tipo") == "transposicao"
                        and dn_t in (p.get("dn") or [])
                        and sis in (p.get("sistema") or [])), None)
            cod = cod or f"curva-transposicao-{dn_t}-sold"
            k = (cod, "transposicao", "Curva de transposição", dn_t, sis)
            pecas[k] = pecas.get(k, 0) + 1
            pr = por_ramal.setdefault(ramal, {"sistema": sis, "dn": dn_t,
                                              "tubo_m": 0.0, "pecas": {}})
            pr["pecas"][cod] = pr["pecas"].get(cod, 0) + 1
        elif "luva" in d:
            lv = d["luva"]
            # a luva do registro já foi contada junto com o registro
            pass
        else:
            # RAMAL
            sis = d.get("sistema") or "?"
            dn = int(d.get("dn") or 0)
            ramal = d.get("ramal") or g.name
            m = comprimento_trechos(trechos_do_ramal(d))
            tubos[(sis, dn)] = tubos.get((sis, dn), 0.0) + m
            pr = por_ramal.setdefault(ramal, {"sistema": sis, "dn": dn,
                                              "tubo_m": 0.0, "pecas": {}})
            pr["tubo_m"] = pr.get("tubo_m", 0.0) + m

    itens = []
    for (sis, dn), metros in sorted(tubos.items()):
        barras = 0
        if metros > 0:
            n = int(-(-metros // BARRA_LEN))     # teto
            barras = n
        itens.append({
            "categoria": "tubo", "codigo": f"tubo-{sis}-{dn}",
            "descricao": f"Tubo PVC {SISTEMAS_NOME.get(sis, sis)} DN{dn}",
            "sistema": sis, "dn": dn, "unidade": "m",
            "quantidade": round(metros, 3),
            "barras_6m": barras,
            "peso_kg_m": PESO_TUBO_KGM.get(dn) if dn in PESO_TUBO_KGM else None,
        })
    for (cod, tipo, nome, dn, sis), qtd in sorted(pecas.items()):
        itens.append({
            "categoria": tipo if tipo in ("registro", "luva",
                                          "transposicao", "caixa") else "peca",
            "codigo": cod, "descricao": f"{nome} DN{dn}",
            "sistema": sis, "dn": dn, "unidade": "un",
            "quantidade": qtd,
        })
    for i in itens:
        item = next((p for p in CATALOGO if p.get("codigo") == i["codigo"]), None)
        if item:
            i["preco_unitario"] = (item or {}).get("preco", {}).get("valor")
            i["origem_preco"] = (item or {}).get("preco", {}).get("origem") or "NC"
        elif i["categoria"] == "tubo":
            preco = PRECO_TUBO.get((i["sistema"], i["dn"]))
            i["preco_unitario"] = preco
            i["origem_preco"] = "SINAPI SP Out/2026" if preco else "NC"
        elif i["categoria"] == "caixa":
            # CAIXA: o preço sai de PRECO_CAIXA (por tipo e bitola). Não há
            # composição pública para todas as bitolas — a que não tem fica
            # como NC, que o HTML mostra como «SEM PREÇO».
            preco, origem = PRECO_CAIXA.get(
                i["codigo"], (None, "NC"))
            i["preco_unitario"] = preco
            i["origem_preco"] = origem
        elif i["categoria"] == "registro":
            # REGISTRO: o código é «registro-<tipo>» e NÃO tem o DN — o DN
            # vem no campo próprio. Por isso a tabela é indexada pelo par
            # (tipo, dn): sem este ramo, o registro nunca teve preço, porque
            # o código nunca existe no CATALOGO (o registro é detectado do
            # eixo, não é item de catálogo).
            tipo_reg = i["codigo"].replace("registro-", "", 1)
            preco = PRECO_REGISTRO.get((tipo_reg, int(i.get("dn") or 0)))
            i["preco_unitario"] = preco
            i["origem_preco"] = "estimativa" if preco else "NC"
        else:
            i["preco_unitario"] = None
            i["origem_preco"] = "NC"

    if not itens:
        avisos.append("Nenhum ramal encontrado no documento.")
    return {
        "schema": "inge-hidraulica-schedule", "versao": 1,
        "obra": obra,
        "gerado_em": None,
        "sistemas": sorted({i["sistema"] for i in itens if i["sistema"]}),
        "itens": itens,
        "por_ramal": [dict(ramal=k, **v) for k, v in sorted(por_ramal.items())],
        "avisos": avisos,
    }


def _pasta_do_documento(viewport, app=None) -> str | None:
    """A pasta do ``.igz`` salvo, ou None.

    No IngeTrazo o caminho fica em ``app.window._current_path`` (a janela),
    não na cena — ``scene.path`` não existe e ``viewport.windowFilePath()``
    vem vazio.
    """
    import os

    candidatos = []
    if app is not None:
        try:
            candidatos.append(getattr(app.window, "_current_path", None))
            candidatos.append(getattr(getattr(app.window, "_doc", None),
                                      "path", None))
        except Exception:  # noqa: BLE001
            pass
    try:
        wf = getattr(viewport, "windowFilePath", None)
        if callable(wf):
            candidatos.append(wf())
    except Exception:  # noqa: BLE001
        pass
    for attr in ("path", "document_path", "file_path"):
        try:
            candidatos.append(getattr(viewport, attr, None))
        except Exception:  # noqa: BLE001
            pass
    for c in candidatos:
        if not c:
            continue
        try:
            txt = os.fspath(c)       # str ou pathlib.Path
        except TypeError:
            continue
        if txt and os.path.isfile(txt):
            return os.path.dirname(txt)
    return None


def salvar_schedule(viewport, pasta: str | None = None, app=None) -> str:
    """Grava o schedule em JSON (+ CSV) — NA PASTA DO ARQUIVO PRINCIPAL.

    É essa saída que a IA consome para pesquisar preços E a que o HTML lê.
    Quando a pasta não é dada, usa a pasta do ``.igz`` salvo; se o documento
    nunca foi salvo, cai em Documentos.
    """
    import csv
    import datetime
    import json
    import os

    scene = viewport.scene
    dados = lista_de_materiais(scene, getattr(scene, "name", "") or "")
    dados["gerado_em"] = datetime.datetime.now().isoformat(timespec="seconds")
    if not pasta:
        pasta = _pasta_do_documento(viewport, app)
        if not pasta:
            pasta = os.path.join(os.path.expanduser("~"), "Documents")
    os.makedirs(pasta, exist_ok=True)
    nome = _nome_base(pasta)
    json_path = os.path.join(pasta, nome + ".json")
    csv_path = os.path.join(pasta, nome + ".csv")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Categoria", "Codigo", "Descricao", "Sistema", "DN",
                    "Unidade", "Quantidade", "Barras 6m", "Preco unit.",
                    "Origem preco"])
        for i in dados["itens"]:
            w.writerow([i["categoria"], i["codigo"], i["descricao"],
                        i["sistema"], i["dn"], i["unidade"],
                        i["quantidade"], i.get("barras_6m") or "",
                        i.get("preco_unitario") or "", i.get("origem_preco")])
    # o HTML ao lado dos dados: um pacote só, na mesma pasta.
    # PRINCIPAL: o HTML embutido na extensão (funciona em qualquer
    # instalação, inclusive a do catálogo, que traz só o .py).
    # RESERVA: copiar um arquivo solto, se por algum motivo o embutido
    # falhar — assim o pacote nunca sai sem a página de orçamento sem que
    # o usuário seja avisado.
    escrito = None
    try:
        escrito = _escrever_html_embutido(pasta)
    except Exception as exc:  # noqa: BLE001
        log.warning("hidraulica: HTML embutido falhou: %s", exc)
    if escrito is None:
        try:
            escrito = _copiar_html(pasta)
        except Exception as exc:  # noqa: BLE001
            log.warning("hidraulica: não copiei o ListaMateriais.html: %s",
                        exc)
    dados["_html_copiado"] = escrito
    return json_path


def _nome_base(pasta: str) -> str:
    """O nome-base dos arquivos: no IDIOMA ativo, sem duplicar.

    O usuário em espanhol espera «presupuesto_hidraulico.json», não
    «orcamento_hidraulico.json». E se a pasta já tem um arquivo de uma
    execução em outro idioma, o novo usa o MESMO nome — senão uma mesma
    obra acumularia dois orçamentos, um em cada idioma.
    """
    import os

    nomes = {
        "pt": "orcamento_hidraulico",
        "es": "presupuesto_hidraulico",
        "en": "hydraulic_budget",
    }
    # se a pasta já tem um pacote de outro idioma, mantém o que está lá
    for base in nomes.values():
        if os.path.isfile(os.path.join(pasta, base + ".json")):
            return base
    return nomes.get(_idioma, nomes["pt"])


def _nome_html() -> str:
    """O nome do arquivo da página de orçamento, no idioma ativo."""
    return {"pt": "ListaMateriais.html",
            "es": "ListaMateriales.html",
            "en": "MaterialList.html"}.get(_idioma, "ListaMateriais.html")


def _nome_pdf() -> str:
    """O nome do PDF da lista, no idioma ativo."""
    return {"pt": "lista_materiais.pdf",
            "es": "lista_materiales.pdf",
            "en": "bill_of_materials.pdf"}.get(_idioma,
                                               "lista_materiais.pdf")


def _locais_do_html() -> list:
    """Onde procurar o ListaMateriais.html, em ordem de preferência.

    A extensão é UM arquivo .py: o HTML não vem junto quando ela é instalada
    pelo catálogo. Então ele é procurado em vários lugares — o que dá certo
    em cada forma de distribuição:

    1. ao lado do ``hidraulica.py`` (clone do repositório, pasta de dev);
    2. ao lado do repositório, em ``src/`` (layout do GitHub);
    3. em **Documentos** (onde o usuário guardou o pacote baixado);
    4. em **Downloads** (o navegador salva ali por padrão).
    """
    import os

    aqui = os.path.dirname(os.path.abspath(__file__))
    casa = os.path.expanduser("~")
    return [
        os.path.join(aqui, "ListaMateriais.html"),
        os.path.join(aqui, "..", "ListaMateriais.html"),
        os.path.join(aqui, "..", "src", "ListaMateriais.html"),
        os.path.join(aqui, "..", "docs", "ListaMateriais.html"),
        os.path.join(casa, "Documents", "ListaMateriais.html"),
        os.path.join(casa, "OneDrive", "Documents", "ListaMateriais.html"),
        os.path.join(casa, "Desktop", "ListaMateriais.html"),
        os.path.join(casa, "Downloads", "ListaMateriais.html"),
        os.path.join(casa, "OneDrive", "Downloads", "ListaMateriais.html"),
    ]


#: TAMPAS e RALOS que cobrem as caixas — geometria do desenho do usuário,
#: guardada aqui para os projetos novos terem a mesma peça do projeto de
#: referência. Cada peça vem com o CENTRO EM (0,0) e a base em z=0, na
#: medida de fábrica: a extensão posiciona, não redesenha.
#:
#: Comprimido (zlib+base64) porque o JSON cru são ~150 KB; assim são ~30 KB.
ASSETS_B64 = (
    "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"
    "qhYFLU3DTih//vz33/89CtFF"
)

ASSETS_CACHE: dict = {}


def assets() -> dict:
    """As peças de cobertura: ``{nome: {"vertices": [...], "faces": [...]}}``.

    Os vértices estão em METROS e a peça está centrada em X/Y, apoiada em
    z = 0. Lido uma vez só (é sempre o mesmo conteúdo).
    """
    if "d" not in ASSETS_CACHE:
        import base64
        import json
        import zlib

        try:
            cru = zlib.decompress(base64.b64decode(ASSETS_B64))
            ASSETS_CACHE["d"] = json.loads(cru.decode("utf-8"))
        except Exception:  # noqa: BLE001
            ASSETS_CACHE["d"] = {}
    return ASSETS_CACHE["d"]


def nome_asset(lado_mm: float, ralo: bool) -> str:
    """A peça de cobertura que serve a um corpo de ``lado_mm``.

    O ralo vai sobre a caixa sifonada; a tampa, sobre a gordura e a de
    inspeção. A escolha é pela MEDIDA mais próxima entre as que existem.
    """
    tabela = assets() or {}
    prefixo = "Ralo" if ralo else "Tampa"
    melhor = None
    for nome, dado in tabela.items():
        if not nome.startswith(prefixo):
            continue
        vs = dado.get("vertices") or []
        if not vs:
            continue
        xs = [v[0] for v in vs]
        lado = (max(xs) - min(xs)) * 1000.0
        dif = abs(lado - lado_mm)
        if melhor is None or dif < melhor[0]:
            melhor = (dif, nome)
    return melhor[1] if melhor else ""


def malha_do_asset(nome: str):
    """A malha do asset, centrada na origem. ``None`` se não existir."""
    from core.mesh import Mesh

    dado = (assets() or {}).get(nome) or {}
    vs = dado.get("vertices") or []
    if not vs:
        return None
    m = Mesh()
    mapa = []
    for p in vs:
        mapa.append(len(mapa))
    # add_face cria os vértices: a lista acima só numera
    for f in dado.get("faces") or []:
        try:
            m.add_face([QVector3D(vs[i][0], vs[i][1], vs[i][2]) for i in f])
        except Exception:  # noqa: BLE001
            continue
    return m if m.faces else None


#: O ListaMateriais.html, EMBUTIDO na extensão (comprimido em zlib e em
#: base64). A extensão é UM arquivo .py: quem instala pelo catálogo não
#: recebe o HTML ao lado, e sem ele o pacote saía sem a página de
#: orçamento. Agora ele é escrito na pasta do projeto junto com o JSON.
HTML_EMBUTIDO_B64 = (
    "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"
)


def _html_embutido() -> str:
    """O texto do ListaMateriais.html (descomprime o que está no fonte)."""
    import base64
    import zlib

    try:
        return zlib.decompress(
            base64.b64decode(HTML_EMBUTIDO_B64)).decode("utf-8")
    except Exception:  # noqa: BLE001
        return ""


def _escrever_html_embutido(pasta: str) -> str | None:
    """Escreve o ListaMateriais.html na ``pasta``. Devolve o caminho.

    É o caminho PRINCIPAL: o HTML viaja dentro da extensão, então o pacote
    sai completo em qualquer máquina, instalada pelo catálogo ou não.
    """
    import os

    texto = _html_embutido()
    if not texto:
        return None
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, _nome_html())
    # não reescreve à toa: só se o conteúdo mudou (o arquivo pode estar
    # aberto no navegador, e reescrever sempre não acrescenta nada)
    try:
        if os.path.isfile(destino):
            with open(destino, encoding="utf-8") as f:
                if f.read() == texto:
                    return destino
    except Exception:  # noqa: BLE001
        pass
    with open(destino, "w", encoding="utf-8", newline="") as f:
        f.write(texto)
    return destino


def _copiar_html(pasta: str) -> str | None:
    """Copia o ListaMateriais.html para a pasta dos dados.

    Devolve o caminho copiado, ou ``None`` se o arquivo não foi encontrado
    (o JSON/CSV e o PDF continuam valendo — o HTML é só a página de
    orçamento; sem ele o usuário ainda abre o JSON à mão).
    """
    import os
    import shutil

    destino = os.path.join(pasta, _nome_html())
    for origem in _locais_do_html():
        if not os.path.isfile(origem):
            continue
        if os.path.abspath(origem) == os.path.abspath(destino):
            return destino
        shutil.copy2(origem, destino)
        return destino
    return None


def _html_da_lista(dados: dict, totais: dict | None = None) -> str:
    """A lista de materiais como página A4 (para imprimir em PDF)."""
    import html as _h

    totais = totais or {}
    sis_nome = {k: nome_sistema(k) for k in ("AF", "AQ", "EG", "PL")}
    cat_nome = {k: tr("cat_" + k) for k in
                ("tubo", "peca", "registro", "luva", "transposicao", "caixa")}
    brl = lambda v: ("R$ " + f"{v:,.2f}".replace(",", "X")
                     .replace(".", ",").replace("X", "."))  # noqa: E731

    linhas = []
    # A ORDEM inclui TODAS as categorias: sem «caixa» e «transposicao» aqui,
    # o PDF simplesmente não as listava (a tela mostrava, o papel não).
    ordem = ["tubo", "peca", "registro", "luva", "transposicao", "caixa"]
    por_cat: dict = {}
    for i in dados.get("itens") or []:
        por_cat.setdefault(i["categoria"], []).append(i)
    total_mat = 0.0
    for cat in ordem:
        if cat not in por_cat:
            continue
        linhas.append(
            f'<tr><td colspan="9" style="background:#eef3f7;font-weight:bold">'
            f'{cat_nome.get(cat, cat)}</td></tr>')
        for i in por_cat[cat]:
            pu = i.get("preco_unitario")
            q = i.get("quantidade") or 0
            tot = (pu or 0) * q if pu else None
            if tot:
                total_mat += tot
            barras = i.get("barras_6m")
            linhas.append(
                "<tr>"
                f"<td>{_h.escape(str(i.get('codigo') or ''))}</td>"
                f"<td>{_h.escape(str(i.get('descricao') or ''))}</td>"
                f"<td align='center'>{i.get('sistema')}</td>"
                f"<td align='right'>{i.get('dn') or ''}</td>"
                f"<td align='right'>{q:.2f}".replace(".", ",")
                + "</td>"
                f"<td align='center'>{_h.escape(str(i.get('unidade') or ''))}</td>"
                f"<td align='right'>{barras or ''}</td>"
                f"<td align='right'>{brl(pu) if pu else tr('pdf_sem_preco')}</td>"
                f"<td align='right'>{brl(tot) if tot else '—'}</td>"
                "</tr>")
    linhas.append(
        f"<tr><td colspan='8' align='right'><b>{tr('pdf_total')}</b></td>"
        f"<td align='right'><b>{brl(total_mat)}</b></td></tr>")

    extras = ""
    if totais:
        for rot, v in totais.items():
            extras += (f"<tr><td>{_h.escape(rot)}</td>"
                       f"<td align='right'>{brl(v)}</td></tr>")

    ramais = ""
    for r in dados.get("por_ramal") or []:
        ramais += (f"<tr><td>{_h.escape(str(r.get('ramal')))}</td>"
                   f"<td align='center'>{r.get('sistema')}</td>"
                   f"<td align='right'>{r.get('dn') or ''}</td>"
                   f"<td align='right'>{(r.get('tubo_m') or 0):.2f}"
                   .replace(".", ",") + "</td>"
                   f"<td align='right'>{int(-(-(r.get('tubo_m') or 0)//6))}</td>"
                   f"<td>{', '.join(f'{k} ×{v}' for k, v in (r.get('pecas') or {}).items())}</td>"
                   "</tr>")

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
 body{{font-family:"Segoe UI",Arial,sans-serif;font-size:9pt;color:#1d2733}}
 h1{{font-size:15pt;margin:0 0 2pt}}
 .sub{{color:#5c6b7a;font-size:8pt;margin-bottom:8pt}}
 table{{border-collapse:collapse;width:100%}}
 th{{background:#f0f4f7;font-size:8pt;text-align:left;padding:3pt;
     border-bottom:1pt solid #c8d2db}}
 td{{padding:3pt;border-bottom:.5pt solid #e2e8ee;font-size:8pt}}
 h2{{font-size:10pt;margin:12pt 0 4pt}}
</style></head><body>
<h1>{tr('pdf_titulo')}</h1>
<div class="sub">{tr('pdf_obra')}: {_h.escape(str(dados.get('obra') or '—'))} ·
 {tr('pdf_gerado')}: {_h.escape(str(dados.get('gerado_em') or '—'))}</div>
<table>
<tr><th>{tr('pdf_codigo')}</th><th>{tr('pdf_descricao')}</th>
<th>{tr('pdf_sist')}</th><th>DN</th>
<th>{tr('pdf_qtd')}</th><th>{tr('pdf_un')}</th><th>{tr('pdf_barras')}</th>
<th>{tr('pdf_preco')}</th>
<th>{tr('pdf_totalcol')}</th></tr>
{''.join(linhas)}
</table>
{f"<h2>{tr('pdf_resumo')}</h2><table>{extras}</table>" if extras else ""}
{f"<h2>{tr('pdf_por_ramal')}</h2><table><tr><th>{tr('pdf_ramal')}</th>"
 f"<th>{tr('pdf_sist')}</th><th>DN</th>"
 f"<th>m</th><th>{tr('pdf_barras')}</th><th>{tr('pdf_pecas')}</th></tr>"
 + ramais + "</table>"
 if ramais else ""}
</body></html>"""


def salvar_pdf_lista(viewport, caminho: str,
                     totais: dict | None = None) -> str:
    """Gera o PDF da lista de materiais (A4, paisagem)."""
    from PySide6.QtGui import (QPageLayout, QPageSize, QPagedPaintDevice,
                               QPdfWriter, QTextDocument)

    dados = lista_de_materiais(viewport.scene,
                               getattr(viewport.scene, "name", "") or "")
    html = _html_da_lista(dados, totais)
    w = QPdfWriter(str(caminho))
    w.setPdfVersion(QPagedPaintDevice.PdfVersion_A1b)
    w.setPageSize(QPageSize(QPageSize.A4))
    try:
        w.setPageOrientation(QPageLayout.Landscape)
    except Exception:  # noqa: BLE001
        w.setPageOrientation(QPagedPaintDevice.Landscape)
    w.setTitle("Lista de materiais hidráulicos")
    w.setCreator("IngeTrazo · extensão Hidráulica")
    doc = QTextDocument()
    doc.setHtml(html)
    doc.print_(w)
    del w
    return caminho


# ---------------------------------------------------------------------------
# CAIXAS (sifonada, de gordura, de passagem)
# ---------------------------------------------------------------------------
#
# Por que a caixa NÃO é uma peça de eixo como o joelho: ela não nasce de um
# ângulo do traçado. Nasce de um PONTO que o projetista marca em planta — o
# círculo que ele desenha onde a caixa vai ficar. O tubo chega nela por
# fora; a caixa é um objeto do documento, com a sua própria geometria e o
# seu próprio registro no orçamento.
#
# Cotas do fabricante (Tigre, corpo de caixa sifonada), em mm:
#   A  = altura do corpo            B  = altura das ENTRADAS (eixo)
#   D1 = diâmetro do corpo          D2 = diâmetro da SAÍDA
#   D3 = diâmetro das ENTRADAS
# A bitola «LxPxA» é a medida EXTERNA em planta e a altura do corpo: é ela
# que dá o diâmetro do círculo que o usuário desenha.
#: Desnível PEDIDO da SAÍDA em relação às ENTRADAS (metros).
#:
#: O pedido foi 9 cm, mas há um limite físico: a boca da saída não pode sair
#: abaixo do FUNDO do corpo, e o fundo está a cota B das entradas (56 mm na
#: bitola menor). Então o desnível REAL é ``min(DESNIVEL_SAIDA, B − folga)``
#: — 2 a 5 cm nas bitolas do catálogo. O 9 cm só apareceria numa caixa mais
#: funda; fica registrado aqui para não se perder a intenção do projeto.
DESNIVEL_SAIDA = 0.09

#: Quantas ENTRADAS a caixa sifonada tem (a peça que atende à NBR 8160).
ENTRADAS_CAIXA = 7

CAIXAS = {
    "sifonada": {
        "nome": "Caixa sifonada",
        "ifc": "IfcWasteTerminal",
        "norma": "NBR 8160:1999",
        #: A norma exige fecho hídrico > 50 mm. A cota F do fabricante é o
        #: fecho; o catálogo traz F só para a girável 100x140x50 (50,5 mm).
        "fecho_min_mm": 50.0,
        "bitolas": {
            # NESTA família de caixas a tabela do fabricante dá:
            #   A = altura do corpo · B = cota das ENTRADAS acima do fundo
            #   D1 = diâmetro do CORPO · D2 = diâmetro da SAÍDA
            # A entrada é DN 40 em todas (é o diâmetro do ramal que chega).
            "100x100x50": {"A": 100, "B": 56, "D1": 101.6,
                           "D2": 50.7, "entrada": 40},
            "100x150x50": {"A": 155, "B": 105, "D1": 101.6,
                           "D2": 50.7, "entrada": 40},
            "150x150x50": {"A": 155, "B": 105, "D1": 150,
                           "D2": 50.7, "entrada": 40},
            "150x185x75": {"A": 185, "B": 121, "D1": 150,
                           "D2": 75.5, "entrada": 40},
            "250x172x50": {"A": 172, "B": 111, "D1": 250,
                           "D2": 50.7, "entrada": 40},
            "250x230x75": {"A": 230, "B": 169, "D1": 250,
                           "D2": 75.5, "entrada": 50.7},
        },
    },
    # CAIXA SIFONADA GIRAFÁVEL — a tampa gira: o ralo pode ir para qualquer
    # lado em planta, que é o que salva o caso em que o tubo de saída fica
    # contra a parede. Cotas da tabela do fabricante (NBR 8160).
    "sifonada_giravel": {
        "nome": "Caixa sifonada girafável",
        "ifc": "IfcWasteTerminal",
        "norma": "NBR 8160:1999",
        "fecho_min_mm": 50.0,
        "giravel": True,
        "bitolas": {
            # NESTA família (girafável) a tabela do fabricante dá:
            #   D  = diâmetro do corpo  ·  F = fecho hídrico
            #   H  = altura total com a grelha
            #   D1 = diâmetro das ENTRADAS  ·  D2 = diâmetro da SAÍDA
            # (nas caixas comuns acima, o D1 é o CORPO — são tabelas
            # diferentes do mesmo fabricante, não confundir.)
            "100x140x50": {"A": 141.5, "B": 105.0, "corpo": 101.6,
                           "entrada": 50.7, "D2": 40.0,
                           "F": 50.5, "H": 141.5},
            "150x170x75": {"A": 174.0, "B": 130.0, "corpo": 150.4,
                           "entrada": 76.0, "D2": 40.0,
                           "F": 65.6, "H": 174.0},
        },
    },
    # CAIXA DE GORDURA — recebe o esgoto da cozinha e RETÉM a gordura
    # dentro da caixa (o sifão) para que não siga pela tubulação. É a peça
    # que atende a 1 cozinha residencial pela NBR 8160.
    "gordura": {
        "nome": "Caixa de gordura",
        "ifc": "IfcWasteTerminal",
        "norma": "NBR 8160:1999",
        "fecho_min_mm": 50.0,
        "tampa": "quadrada",       # leva a TAMPA 150x150 do desenho
        "bitolas": {
            # Cotas do fabricante, em mm — ATENÇÃO À ORIGEM DAS MEDIDAS:
            #   A/E  = lado da tampa quadrada · D = corpo · H = altura
            #   C    = cota das ENTRADAS medida DO TOPO (96 mm)
            #   B    = cota da SAÍDA medida DO TOPO (217 mm)
            # DN1 = saída (100) · DN2/DN3 = entradas (50 e 75).
            #
            # As duas cotas são do TOPO PARA BAIXO, não do fundo para cima.
            # Lidas ao contrário, a saída ficava ACIMA das entradas — o
            # oposto da peça: as 3 entradas estão no alto (92 mm do topo) e
            # a saída desce 217 mm, para o esgoto cair por gravidade.
            # A/E = lado da tampa (388 x 415) · D = corpo · H = ALTURA
            # C   = cota das ENTRADAS medida DO TOPO (96 mm)
            # B   = cota da SAIDA medida DO TOPO (217 mm)
            # DN1 = saída (100) · DN2 = 50 · DN3 = 75
            #
            # As duas cotas são do TOPO para baixo. Lidas ao contrário, a
            # saída ficava ACIMA das entradas — o oposto da peça: as 3
            # entradas estão no alto (96 mm do topo) e a saída desce 217 mm.
            "388x415x567": {"A": 567.0, "E": 415.0, "C": 96.0,
                            "B": 217.0, "D": 300.0, "H": 567.0,
                            "corpo": 340.0, "entrada": 75.0, "D2": 100.0,
                            "F": 96.0, "topo": True, "lado_tampa": 388.0},
        },
    },
    # CAIXA DE INSPEÇÃO / INTERLIGAÇÃO — caixa de passagem onde se
    # inspecionam e se ligam trechos de esgoto. Não sifona: é passagem.
    "inspecao": {
        "nome": "Caixa de inspeção",
        "ifc": "IfcWasteTerminal",
        "norma": "NBR 8160:1999",
        "tampa": "quadrada",       # leva a TAMPA 150x150
        "bitolas": {
            # A/C = lado externo (com a aba da tampa) · D = corpo
            # H = ALTURA TOTAL da peça (249 mm — peça baixa)
            # DN = diâmetro dos 4 dutos
            #
            # B = cota do EIXO DOS DUTOS acima do FUNDO. No desenho do
            # fabricante os 4 dutos ficam perto da BASE, não no meio: a
            # peça é rasa (249 mm) e a união dos ramais acontece no fundo,
            # para o esgoto correr por gravidade. 120 mm deixa o duto de
            # DN100 inteiro acima do fundo com folga.
            "388x458x249": {"A": 249.0, "C": 458.0, "D": 300.0,
                            "H": 249.0, "B": 75.0,
                            "corpo": 300.0, "entrada": 100.0,
                            "D2": 100.0, "entradas": 4,
                            "lado_tampa": 388.0},
        },
    },
}

#: Diâmetro do círculo (mm) → bitola da caixa. O usuário desenha o círculo
#: com o diâmetro externo em planta; é por ele que a bitola é escolhida.
def _diametro_do_corpo(c: dict) -> float:
    """O diâmetro EXTERNO do corpo, em mm, venha de que tabela vier.

    As caixas comuns trazem o corpo em ``D1``; as girafáveis trazem o corpo
    em ``corpo`` e usam ``D1`` para as entradas. Aqui os dois formatos viram
    um só — é o valor que o círculo desenhado em planta representa.
    """
    if c.get("corpo"):
        return float(c["corpo"])
    return float(c.get("D1") or 0)


def _diametro_entrada(c: dict) -> float:
    """O diâmetro das ENTRADAS, em mm (DN do ramal que chega)."""
    return float(c.get("entrada") or c.get("D3") or 40)


def verifica_caixa(tipo: str, bitola: str) -> list:
    """Avisos normativos da caixa. Lista vazia = tudo conforme.

    A NBR 8160 exige **fecho hídrico maior que 5 cm** em caixa sifonada.
    O fabricante destaca a mesma coisa na ficha («ATENDE! O fecho hídrico
    é maior que 5 cm») — é a garantia de que o gás do coletor não volta.

    Só avisamos sobre o que está documentado: as bitolas sem a cota F no
    catálogo **não** são aprovadas nem reprovadas — ficam sem verificação.
    """
    tabela = (CAIXAS.get(tipo) or {})
    c = (tabela.get("bitolas") or {}).get(bitola)
    if not c:
        return []
    avisos = []
    minimo = float(tabela.get("fecho_min_mm") or 50.0)
    F = c.get("F")
    if F is None:
        avisos.append(
            f"Fecho hídrico de {bitola} não consta do catálogo: confira na "
            f"ficha do fabricante que passa de {minimo:.0f} mm (NBR 8160).")
    elif float(F) <= minimo:
        avisos.append(
            f"Fecho hídrico {float(F):.1f} mm NÃO atende à NBR 8160 "
            f"(exige mais de {minimo:.0f} mm).")
    return avisos


def _bitola_do_circulo(diametro_m: float, tipo: str = "sifonada") -> str | None:
    """A bitola cujo D1 mais se aproxima do diâmetro do círculo desenhado."""
    tabela = (CAIXAS.get(tipo) or {}).get("bitolas") or {}
    if not tabela:
        return None
    d = float(diametro_m) * 1000.0
    melhor = None
    for bitola, c in tabela.items():
        dif = abs(_diametro_do_corpo(c) - d)
        if melhor is None or dif < melhor[0]:
            melhor = (dif, bitola)
    # 15 mm de tolerância: cobre o traço à mão e o arredondamento do círculo
    return melhor[1] if melhor and melhor[0] <= 15.0 else None


def gerar_caixa(tipo: str, bitola: str, centro, altura_eixo: float | None = None,
                lados: int = 24):
    """A malha da CAIXA: corpo cilíndrico, GRELHA quadrada e os bocais.

    **7 ENTRADAS e 1 SAÍDA** (conforme a peça que atende à NBR 8160). As
    entradas ficam na cota do eixo (``C.z``); a SAÍDA fica ABAIXO delas —
    é o declive que a caixa impõe ao ramal que sai. O desnível é de
    aproximadamente 9 cm (o fabricante não publica a cota; 90 mm é o que
    cabe entre a cota das entradas e o fundo do corpo).

    Os bocais têm diâmetro LIGEIRAMENTE MAIOR que o tubo, para ler como a
    bolsa que abraça a tubulação que chega (é a mesma folga do soquete das
    conexões).

    É um INDICATIVO, não o molde de fábrica: o que importa para o projeto é
    o volume que a caixa ocupa e onde a tubulação entra e sai.

    ``c["corpo"]`` é o diâmetro EXTERNO do corpo (é ele que o círculo
    desenhado em planta representa). Nas bitolas em que não consta, vale o
    maior entre as entradas e a saída.
    """
    from core.mesh import Mesh

    m = Mesh()
    C = centro if isinstance(centro, QVector3D) else QVector3D(*centro)
    tab = (CAIXAS.get(tipo) or {}).get("bitolas") or {}
    c = tab.get(bitola)
    if not c:
        return m
    # As cotas do fabricante: D1 = ENTRADAS, D2 = SAIDA, e o corpo externo
    # vem em "corpo" (nas bitolas novas) ou é o D1 antigo.
    d_ent = _diametro_entrada(c) / 1000.0
    d_sai = float(c["D2"]) / 1000.0
    d_corpo = _diametro_do_corpo(c) / 1000.0
    B = float(c["B"]) / 1000.0            # cota das entradas (acima do fundo)
    # ALTURA DO CORPO. A tabela da caixa de inspeção/gordura dá a ALTURA
    # TOTAL em ``H`` (249 mm na de inspeção — peça rasa); a de sifonada dá
    # em ``A``. Sem isto a inspeção saía com 388 mm de altura, três vezes
    # o que ela mede.
    A = float(c.get("H") or c["A"]) / 1000.0
    esp = max(0.003, d_corpo * 0.02)
    # Folga da bolsa: o bocal é MAIOR que o tubo, como o soquete das
    # conexões. É o que faz o bocal «abraçar» a tubulação: com 12% de
    # folga, um tubo de 75 entra num bocal de 84, e o de 100 num de 112.
    folga = FOLGA_BOCAL

    # Corpo: cilindro oco com fundo e boca. O centro recebido é o ponto do
    # EIXO — o das ENTRADAS: é onde a tubulação chega, e é o que o clique
    # no ramal dá.
    #
    # ATENÇÃO à diferença entre as duas famílias de tabela:
    #   sifonada / inspeção → ``B`` = altura do eixo acima do FUNDO
    #   gordura             → ``C``/``B`` = cotas DO TOPO para baixo, e o
    #                         ``B`` é a da SAÍDA, não a das entradas.
    # Usar ``B`` como altura do eixo na gordura punha a caixa 217 mm acima
    # do tubo (o eixo ficava a 96 mm do topo, não a 217).
    raio = d_corpo / 2.0
    if c.get("topo"):
        # eixo das ENTRADAS fica C acima... não: C abaixo do TOPO.
        z1 = C.z() + (float(c["C"]) / 1000.0)   # topo
        z0 = z1 - A                             # fundo
    else:
        z0 = C.z() - B                          # fundo
        z1 = z0 + A                             # topo
    corpo = _cilindro_fechado(C.x(), C.y(), z0, z1, raio, esp, lados)
    for f in corpo:
        m.add_face(list(reversed(f)))
    # GRELHA quadrada, 1,5 mm acima da boca (encostada, as tampas
    # coincidiam e o Inspetor acusava arestas sobrepostas).
    zt = z1 + 0.0015
    for f in _grelha_quadrada(C, raio, zt, esp):
        m.add_face(list(reversed(f)))

    def _bocal(ang, raio_tubo, z, comp_fator=0.42):
        """Um bocal que sai da parede e «abraça» o tubo.

        ``comp_fator`` curto de propósito: com 8 bocais em volta, um pescoço
        comprido faz a caixa parecer um polvo e cobre a grelha na vista de
        cima. O bocal precisa de aparecer — não de dominar a peça.
        """
        d = QVector3D(math.cos(ang), math.sin(ang), 0)
        p0 = QVector3D(C.x(), C.y(), z) + d * (raio * 0.80)
        p1 = p0 + d * (raio_tubo * comp_fator * 2.0)
        bocal = _casca_oca(p0, p1, (raio_tubo / 2.0) * folga, esp, lados)
        if bocal:
            for f in bocal:
                m.add_face(list(reversed(f)))

    # BOCAIS. A caixa SIFONADA tem 8 a 45° (7 entradas + a saída no ângulo
    # que sobra, abaixo das outras). A de INSPEÇÃO tem 4 a 90° e a de
    # GORDURA tem 3 — a norma/fabricante diz quantas cada uma tem.
    n_entradas = int(c.get("entradas") or 0)
    if tipo == "sifonada" or tipo == "sifonada_giravel":
        angulos = [math.radians(i * 45.0) for i in range(8)]
        ang_saida = angulos[4]                # 180°: a saída no lado -X
        for ang in angulos:
            if ang != ang_saida:
                _bocal(ang, d_ent, C.z())
        # SAIDA abaixo das entradas — o declive que a caixa impõe ao ramal.
        z_saida = C.z() - min(DESNIVEL_SAIDA,
                              max(0.0, B - d_sai / 2.0 - esp))
        _bocal(ang_saida, d_sai, z_saida, comp_fator=0.75)
    elif c.get("topo"):
        # CAIXA DE GORDURA: as cotas C (entradas) e B (saída) do fabricante
        # são medidas DO TOPO para baixo. É o que dá o desnível correto:
        # as três entradas ficam no alto (96 mm do topo) e a saída desce
        # 217 mm, para o esgoto cair por gravidade.
        z_ent = z1 - (float(c["C"]) / 1000.0)
        z_sai = z1 - (float(c["B"]) / 1000.0)
        # 3 ENTRADAS a 90° (duas de 75 e uma de 50 — a tabela dá DN2=50 e
        # DN3=75; desenhamos a de 50 numa das laterais, e a SAÍDA no
        # ângulo oposto ao 90°.
        ang_saida = math.pi                   # 180° (lado -X)
        # 4 BOCAIS a 90°: 3 ENTRADAS (uma de DN50 no 0° e DUAS de DN75 em
        # 90° e 270°) e a SAÍDA de DN100 no 180°. Antes o laço era de 3 e
        # a saída caía DENTRO dele — sobravam só duas entradas.
        ang_saida = math.pi                   # 180° (lado -X)
        _bocal(math.radians(90.0), d_ent, z_ent)     # 90°  → DN75
        _bocal(math.radians(270.0), d_ent, z_ent)    # 270° → DN75
        _bocal(0.0, 50.0 / 1000.0, z_ent)            # 0°   → DN50
        _bocal(ang_saida, d_sai, z_sai, comp_fator=0.6)
    else:
        # caixas de PASSAGEM (inspeção): bocais radiais, a 90°, todos na
        # mesma cota; a saída é um deles, com o diâmetro maior.
        n = n_entradas or 3
        ang_saida = math.pi                   # 180° (mesma convenção)
        for i in range(n):
            ang = math.radians(90.0 * i)
            if abs(ang - ang_saida) < 1e-6:
                _bocal(ang, d_sai, C.z(), comp_fator=0.6)
            else:
                _bocal(ang, d_ent, C.z())
    _suavizar_tudo(m)
    return m


def _grelha_quadrada(C: QVector3D, raio: float, z: float, esp: float,
                     n_fendas: int = 5) -> list:
    """A GRELHA da tampa: um prato quadrado raso sobre o corpo.

    Quadrada porque é assim que a peça é — é o que a distingue do tubo na
    vista de planta. O lado é o diâmetro do corpo: mais largo que isso ela
    cobre os bocais na vista de cima, e a peça deixa de ler como caixa com
    entradas.
    """
    lado = raio * 2.0
    meia = lado / 2.0
    z1 = z + max(0.004, raio * 0.10)   # altura do prato
    return _prisma_fechado(C.x(), C.y(), z, z1, meia, esp)


def _prisma_fechado(cx, cy, z0, z1, meia, esp):
    """Prisma quadrado fechado (o prato da grelha).

    Montado face a face como a ``_casca_oca`` monta o cilindro: topo e
    fundo no sentido de FORA, laterais acompanhando o giro. A ordem foi
    acertada contra o Inspetor de Sólidos (6 faces «reversed» = ordem
    errada; o volume fica indefinido).
    """
    x0, x1 = cx - meia, cx + meia
    y0, y1 = cy - meia, cy + meia
    a = [QVector3D(x0, y0, z0), QVector3D(x1, y0, z0),
         QVector3D(x1, y1, z0), QVector3D(x0, y1, z0)]
    b = [QVector3D(x0, y0, z1), QVector3D(x1, y0, z1),
         QVector3D(x1, y1, z1), QVector3D(x0, y1, z1)]
    faces = [list(reversed(b)), list(a)]          # topo (para cima), fundo
    for i in range(4):
        j = (i + 1) % 4
        faces.append([a[j], a[i], b[i], b[j]])    # laterais
    return faces


def _cilindro_fechado(cx, cy, z0, z1, raio, esp, lados):
    """Cilindro fechado (fundo + parede + boca) para o corpo da caixa."""
    a = QVector3D(cx, cy, z0)
    b = QVector3D(cx, cy, z1)
    return _casca_oca(a, b, raio, esp, lados) or []


#: Nome da CAMADA de cada tipo de caixa. Camada própria por tipo é o que
#: permite ligar/desligar só as sifonadas (ou só as de gordura) numa
#: prancha de detalhamento, sem esconder o resto do esgoto.
CAMADA_CAIXA = {
    "sifonada": "Esgoto · Caixas sifonadas",
    "sifonada_giravel": "Esgoto · Caixas sifonadas",
    "gordura": "Esgoto · Caixas de gordura",
    "inspecao": "Esgoto · Caixas de inspeção",
}

#: O mesmo, por idioma — a camada é o que o usuário filtra na prancha.
CAMADA_CAIXA_IDIOMA = {
    "pt": CAMADA_CAIXA,
    "es": {
        "sifonada": "Desagüe · Cajas sifónicas",
        "sifonada_giravel": "Desagüe · Cajas sifónicas",
        "gordura": "Desagüe · Cajas de grasas",
        "inspecao": "Desagüe · Cajas de inspección",
    },
    "en": {
        "sifonada": "Drainage · Floor drain pits",
        "sifonada_giravel": "Drainage · Floor drain pits",
        "gordura": "Drainage · Grease traps",
        "inspecao": "Drainage · Inspection pits",
    },
}


def camada_caixa(tipo: str) -> str:
    """O nome da camada da caixa, no idioma ativo."""
    tab = CAMADA_CAIXA_IDIOMA.get(_idioma) or CAMADA_CAIXA_IDIOMA["pt"]
    return tab.get(tipo, tab.get("sifonada", "Esgoto"))

#: Folga do BOCAL das caixas: o diâmetro do bocal em relação ao tubo.
#: 1,12 = o bocal é 12% maior, para «abraçar» a tubulação que chega (é a
#: mesma ideia do soquete das conexões).
FOLGA_BOCAL = 1.12

#: Altura da TAMPA (ou do RALO) acima do topo da caixa, em metros.
#: 2,2 cm: com 7 mm a tampa ficava escondida dentro do topo da caixa e não
#: aparecia na viewport. O desenho do usuário mostra a tampa em duas partes
#: (prato + aba), então ela precisa de folga para ser vista.
ALTURA_TAMPA = 0.022


def _ponto_no_eixo(scene, ponto, tol: float = 0.40):
    """O eixo (trecho de ramal) mais perto do ponto, até ``tol`` metros.

    A caixa senta na COTA DO EIXO, não na cota do cursor: o projetista
    desenha os eixos abaixo do piso, e a caixa tem de ficar exatamente
    onde a tubulação chega. Devolve ``(projeção, trecho, grupo)`` ou None.
    """
    import math

    melhor = None
    try:
        grupos = list(scene.groups)
    except Exception:  # noqa: BLE001
        return None
    for g in grupos:
        e = getattr(g, "ext", None)
        if not (isinstance(e, dict) and isinstance(e.get(KEY), dict)):
            continue
        d = e[KEY]
        if "peca" in d or "registro" in d or "luva" in d or "caixa" in d:
            continue
        for t in trechos_do_ramal(d):
            a, b = t["a"], t["b"]
            v = [b[i] - a[i] for i in range(3)]
            L2 = sum(x * x for x in v)
            if L2 < 1e-12:
                continue
            w = [ponto[i] - a[i] for i in range(3)]
            s = max(0.0, min(1.0, sum(w[i] * v[i] for i in range(3)) / L2))
            proj = tuple(a[i] + v[i] * s for i in range(3))
            dist = math.dist(tuple(ponto), proj)
            if dist < tol and (melhor is None or dist < melhor[0]):
                melhor = (dist, proj, t, g)
    if melhor is None:
        return None
    return melhor[1], melhor[2], melhor[3]


def _garantir_camada_caixa(scene, tipo: str) -> str | None:
    """A camada do tipo de caixa (cria se não existir)."""
    nome = camada_caixa(tipo)
    if not nome:
        return _garantir_camada(scene, "EG")
    try:
        existentes = {ly.name for ly in scene.layers}
    except Exception:  # noqa: BLE001
        return None
    if nome in existentes:
        return nome
    try:
        from core.layers import Layer
        scene.layers.append(Layer(nome))
        return nome
    except Exception:  # noqa: BLE001
        return None


def _tampa_do_desenho(scene, tipo: str, lado_mm: float):
    """A TAMPA ou o RALO que o usuário desenhou, na medida certa.

    O desenho dele tem quatro componentes soltos: «Tampa 100x100»,
    «Tampa 150x150», «Ralo100x100» e «Ralo150x150». Em vez de eu redesenhar
    a tampa (e ficar diferente da que ele fez), a extensão USA aquela
    geometria: procura o componente cujo lado bate com o corpo da caixa e
    devolve uma malha nova, posicionada sobre a caixa.

    Caixa **sifonada** leva **RALO**; **gordura** e **inspeção** levam
    **TAMPA** — é o que a peça real mostra.
    """
    quer_ralo = tipo.startswith("sifonada")
    prefixo = "Ralo" if quer_ralo else "Tampa"
    # O ALVO é o corpo REAL da caixa (101,6 / 150,4 / 300 / 340), não uma
    # lista fixa de 102/155: com a lista fixa, a caixa de gordura (corpo
    # 300) pegava a Tampa 150x150 — a mais próxima de 155.
    # A caixa de gordura tem corpo 340 e a tampa dela cobre 388 (o lado
    # EXTERNO da tabela), que não existe desenhado: a Tampa 300x300 é a
    # que foi desenhada e é ela que serve.
    alvo = float(lado_mm)

    melhor = None
    for g in getattr(scene, "groups", None) or []:
        n = (getattr(g, "name", "") or "").strip()
        if not n.startswith(prefixo):
            continue
        m = getattr(g, "mesh", None)
        vs = list(getattr(m, "vertices", None) or [])
        if not vs:
            continue
        xs = [v.position.x() for v in vs]
        lado = (max(xs) - min(xs)) * 1000.0
        # a tampa tem de CABER: um pouco maior que o corpo é aceitável
        # (cobre); muito menor, não. O critério é a MENOR sobra de material.
        dif = abs(lado - alvo)
        if melhor is None or dif < melhor[0]:
            melhor = (dif, g, lado)
    if melhor is None or melhor[0] > 55.0:
        return None
    return melhor[1]


class _PecaDeAsset:
    """Um asset (tampa/ralo embutido) com a mesma cara de um grupo da cena.

    ``_acoplar_tampa`` lê ``fonte.mesh.vertices`` e ``.faces``; aqui a
    peça embutida responde igual, para o acoplamento ter UM caminho só —
    venha a tampa do desenho do usuário ou dos assets da extensão.
    """

    def __init__(self, malha):
        self.mesh = malha
        self.name = ""


def _acoplar_tampa(scene, grupo, tipo: str, bitola: str, C, c) -> None:
    """Põe a tampa/ralo sobre a caixa, 7 mm acima, DENTRO do mesmo grupo."""
    from core.group import Group

    lado = _diametro_do_corpo(c)
    fonte = _tampa_do_desenho(scene, tipo, lado)
    nome_asset_usado = ""
    if fonte is None:
        # O usuário não desenhou a tampa neste projeto: usa a peça que já
        # existe embutida (foi desenhada à mão no projeto de referência).
        # É o que faz um projeto novo já sair com a cobertura certa, sem
        # depender de o usuário ter o componente.
        nome_p = nome_asset(lado, tipo.startswith("sifonada"))
        malha_p = malha_do_asset(nome_p) if nome_p else None
        if malha_p is None:
            return
        fonte = _PecaDeAsset(malha_p)
        nome_asset_usado = nome_p
    # A altura do topo da caixa, CALCULADA COMO NO gerar_caixa:
    #   sifonada/inspeção: fundo = centro − B; topo = fundo + A
    #   gordura (topo=True): o centro é o eixo das ENTRADAS, a C abaixo do
    #   topo → topo = centro + C.
    B = float(c["B"]) / 1000.0
    A = float(c.get("H") or c["A"]) / 1000.0
    if c.get("topo"):
        z_topo = C.z() + (float(c["C"]) / 1000.0) + ALTURA_TAMPA
    else:
        z_topo = (C.z() - B) + A + ALTURA_TAMPA
    # nova malha, deslocada para cima da caixa. `Mesh` não tem add_vertex:
    # a cópia é feita FACE A FACE, com QVector3D novos (o add_face cria os
    # vértices e solda os coincidentes).
    from core.mesh import Mesh
    novo = Mesh()
    vs = list(fonte.mesh.vertices)
    if not vs:
        return
    xs = [v.position.x() for v in vs]
    ys = [v.position.y() for v in vs]
    zs = [v.position.z() for v in vs]
    cx = (max(xs) + min(xs)) / 2.0
    cy = (max(ys) + min(ys)) / 2.0
    z0 = min(zs)
    # ESCALONAMENTO a partir do CENTRO: a tampa desenhada pode estar numa
    # medida e a caixa noutra. Em vez de arrastar a peça do usuário para um
    # lugar errado, amplia-se proporcionalmente (a partir do centro da
    # tampa) até cobrir o lado oficial da tabela — o lado EXTERNO da
    # tampa, que é ``lado_tampa``/``E`` e não o diâmetro do corpo.
    lado_oficial = float(c.get("lado_tampa") or c.get("E") or lado)
    lado_peca = max(max(xs) - min(xs), max(ys) - min(ys)) * 1000.0
    escala = (lado_oficial / lado_peca) if lado_peca > 1e-9 else 1.0
    # não distorce além de 1,5×: acima disso é a peça errada, não a escala
    escala = max(1.0, min(escala, 1.5))
    dx, dy, dz = C.x() - cx, C.y() - cy, z_topo - z0
    # A Face não é iterável: os pontos dela vêm em ``face.vertices``
    # (QVector3D) — ``face.loop`` traz Vertex, que não serve ao add_face.
    for f in fonte.mesh.faces:
        try:
            loop = [QVector3D(cx + (p.x() - cx) * escala + dx,
                              cy + (p.y() - cy) * escala + dy,
                              p.z() + dz)
                    for p in f.vertices]
        except Exception:  # noqa: BLE001
            continue
        if len(loop) >= 3:
            novo.add_face(loop)
    if not novo.faces:
        return
    nome = ("Ralo" if tipo.startswith("sifonada") else "Tampa") + \
        f" {bitola}"
    t = Group(novo, name=nome)
    # a tampa é BRANCA (como a do desenho), mesmo dentro do grupo do esgoto
    try:
        t.material = {"color": (1.0, 1.0, 1.0), "opacity": 1.0}
    except Exception:  # noqa: BLE001
        pass
    try:
        t.layer = getattr(grupo, "layer", None)
    except Exception:  # noqa: BLE001
        pass
    try:
        grupo.children.append(t)
    except Exception:  # noqa: BLE001
        scene.groups.append(t)


def inserir_caixa(viewport, tipo: str, bitola: str, centro, ramais=None):
    """Insere uma CAIXA no documento, centrada em ``centro``. 1 undo step.

    A caixa fica como grupo próprio (filho do ramal que a contém, quando há
    um), com ``ext.hidraulica.caixa`` guardando tipo, bitola e cotas — é
    desse dado que saem o orçamento e a planta.
    """
    from core.group import Group
    from core.history import SnapshotImport

    c = ((CAIXAS.get(tipo) or {}).get("bitolas") or {}).get(bitola)
    if not c:
        return None
    C = centro if isinstance(centro, QVector3D) else QVector3D(*centro)
    novo: dict = {}

    def mutate(sc):
        mesh = gerar_caixa(tipo, bitola, C)
        if not mesh.faces:
            return
        nome = f"{nome_caixa(tipo)} {bitola}"
        g = Group(mesh, name=nome)
        g.ext = {KEY: {"caixa": {
            "tipo": tipo, "bitola": bitola,
            "centro": [C.x(), C.y(), C.z()],
            "cotas": dict(c), "ramais": list(ramais or []),
            "norma": CAIXAS[tipo]["norma"], "versao": 1}}}
        # A COR dos elementos de esgoto é a MESMA da tubulação: na hora de
        # detalhar, a peça tem de ler como parte do sistema, não como peça
        # de outro material. O tipo de caixa fica nos dados e na camada.
        try:
            sis = "EG"
            for gg in sc.groups:
                ee = getattr(gg, "ext", None)
                if (isinstance(ee, dict) and isinstance(ee.get(KEY), dict)
                        and (ee[KEY].get("ramal") or "") in (ramais or [])):
                    sis = ee[KEY].get("sistema") or "EG"
                    break
            g.material = {"color": _cor(sis)[:3], "opacity": 1.0}
        except Exception:  # noqa: BLE001
            pass
        # CAMADA própria por tipo de caixa: é o que permite ligar/desligar
        # só as caixas sifonadas numa prancha, ou só as de gordura.
        try:
            g.layer = _garantir_camada_caixa(sc, tipo)
        except Exception:  # noqa: BLE001
            pass
        try:
            g.ifc = {"class": CAIXAS[tipo]["ifc"], "name": nome}
        except Exception:  # noqa: BLE001
            pass
        sc.groups.append(g)
        novo["g"] = g
        # TAMPA ou GRELHA sobre a caixa, no MESMO grupo (7 mm acima).
        _acoplar_tampa(sc, g, tipo, bitola, C, c)

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    return novo.get("g")


def circulos_do_documento(scene) -> list:
    """Os CÍRCULOS (e polígonos fechados) desenhados no documento.

    O IngeTrazo marca a curva em ``edge.curve`` e diz em ``edge.polygon`` se
    é polígono ou círculo. Aqui cada curva fechada vira
    ``{"centro", "raio", "curvo", "arestas"}`` — é o marcador que o
    projetista desenha em planta para dizer «vai uma caixa aqui».
    """
    import math

    saida = []
    try:
        arestas = list(scene.loose_mesh.edges)
    except Exception:  # noqa: BLE001
        return saida
    por_curva: dict = {}
    for e in arestas:
        cid = getattr(e, "curve", None)
        if cid is None:
            continue
        por_curva.setdefault(cid, []).append(e)
    for cid, lista in por_curva.items():
        pts = []
        for e in lista:
            for v in (getattr(e, "a", None), getattr(e, "b", None)):
                if v is not None:
                    pts.append((v.x(), v.y(), v.z()))
        if len(pts) < 6:
            continue
        # centro = média; raio = média das distâncias. Se todas as arestas
        # têm as duas pontas ligadas a duas outras, é fechado.
        grau: dict = {}
        for e in lista:
            for v in (e.a, e.b):
                k = (round(v.x(), 5), round(v.y(), 5), round(v.z(), 5))
                grau[k] = grau.get(k, 0) + 1
        fechado = all(g >= 2 for g in grau.values())
        if not fechado:
            continue
        n = float(len(pts))
        cx = sum(p[0] for p in pts) / n
        cy = sum(p[1] for p in pts) / n
        cz = sum(p[2] for p in pts) / n
        rs = [math.dist(p, (cx, cy, cz)) for p in pts]
        r = sum(rs) / n
        saida.append({"curve": cid, "centro": (cx, cy, cz), "raio": r,
                      "curvo": not bool(getattr(lista[0], "polygon", False)),
                      "arestas": lista})
    return saida
TRANSPOSICAO = {
    "20": {"A": 68, "B": 23, "D": 20, "R": 13, "h": 14.3},
    "25": {"A": 85, "B": 28.4, "D": 25, "R": 16.5, "h": 18.2},
    "32": {"A": 106, "B": 36.2, "D": 32, "R": 20.5, "h": 22.6},
}

DIMENSOES_TIGRE_EXTRA = {"curva_transposicao": TRANSPOSICAO}


def _curva_transposicao(dn: int):
    """As cotas (A, B, D, R, h) da curva de transposição, em metros."""
    c = TRANSPOSICAO.get(str(int(dn)))
    if not c:
        # fora da tabela: proporção do DN25
        f = dn / 25.0
        c = {"A": 85 * f, "B": 28.4 * f, "D": dn, "R": 16.5 * f,
             "h": 18.2 * f}
    return {k: float(v) / 1000.0 for k, v in c.items()}


#: PERFIL do eixo da curva de transposição, MEDIDO NO DESENHO do usuário
#: (DN32, em mm, X da boca esquerda, Y da base). É a peça real desenhada no
#: IngeTrazo: bocas retas, subida suave, coroa arredondada e descida
#: espelhada — não arcos de 90° nem pico. O perfil entra na geometria
#: ESCALADO: X por A/106 e Y por (h do DN / h do DN32).
TRANSPOSICAO_PERFIL = [
    (0.00, 0.00), (13.77, 0.00), (21.44, 0.00), (38.16, 0.00),
    (41.07, 0.10), (43.72, 0.36), (46.34, 0.81), (48.94, 1.43),
    (51.48, 2.22), (53.96, 3.17), (56.38, 4.30), (58.71, 5.58),
    (60.95, 7.01), (63.09, 8.59), (65.13, 10.32), (67.04, 12.17),
    (68.82, 14.14), (70.47, 16.24), (71.97, 18.43), (72.24, 18.90),
    (72.51, 19.50), (73.43, 20.81), (76.81, 25.64), (79.19, 27.92),
    (82.24, 30.85), (88.59, 34.91), (95.62, 37.64), (103.04, 38.96),
    (106.40, 38.89), (109.77, 38.96), (117.19, 37.64), (124.21, 34.91),
    (130.56, 30.85), (132.71, 28.79), (136.00, 25.64), (139.49, 20.65),
    (140.30, 19.48), (140.56, 18.90), (140.83, 18.43), (142.33, 16.24),
    (143.99, 14.14), (145.76, 12.17), (147.68, 10.32), (149.71, 8.59),
    (151.86, 7.01), (154.09, 5.58), (156.43, 4.30), (158.85, 3.17),
    (161.33, 2.22), (163.87, 1.43), (166.46, 0.81), (169.09, 0.36),
    (171.73, 0.10), (174.65, 0.00), (193.51, 0.00), (199.03, 0.00),
    (212.81, 0.00),
]
#: Cota A e altura do perfil acima (DN32), para escalar aos outros DN.
PERFIL_A_MM = 106.4
PERFIL_H_MM = 38.96


def _perfil_do_dn(dn: int) -> list:
    """O perfil do eixo escalado para a bitola: X por A, Y pela subida.

    A subida é proporcional ao DN (a peça tem de vencer o próprio diâmetro
    e mais um pouco), e o comprimento vem do A da tabela do fabricante.
    """
    cotas = _curva_transposicao(dn)
    A = cotas["A"] * 1000.0
    # subida: a do desenho (39 mm no DN32) escalada pelo DN
    h = PERFIL_H_MM * (dn / 32.0)
    fx = A / PERFIL_A_MM
    fy = h / PERFIL_H_MM
    return [(x * fx / 1000.0, y * fy / 1000.0)
            for x, y in TRANSPOSICAO_PERFIL]


def gerar_curva_transposicao(no, direcao, dn: int, lados: int = 24,
                             lado: int = 0):
    """A CURVA DE TRANSPOSIÇÃO: o «pulo» suave (S) sobre outra tubulação.

    O eixo é uma curva CONTÍNUA, não degraus: sobe por um arco de raio R
    (o do fabricante), cruza a coroa e desce por um arco de mesmo raio que
    espelha o primeiro. O desnível h = 2·R·(1−cos θ) sai do raio, então a
    peça sai com o R da tabela — antes eram trechos retos e ficava em
    degraus (o que apareceu no documento).

    ``lado`` gira o plano do pulo em passos de 90° (como a manopla do
    registro): 0 sobe em +Z; 90/180/270 giram em torno do eixo.
    """
    from core.mesh import Mesh

    m = Mesh()
    N = no if isinstance(no, QVector3D) else QVector3D(*no)
    w = _un(direcao if isinstance(direcao, QVector3D) else QVector3D(*direcao))
    cotas = _curva_transposicao(dn)
    A, R, h = cotas["A"], cotas["R"], cotas["h"]
    r = (dn / 2.0) / 1000.0 * FATOR_CORPO
    esp = _esp_da_peca(dn)
    rs = (dn / 2.0) / 1000.0 * FATOR_SOQUETE
    cs = _comp_da_bolsa(dn, A)

    # O plano do pulo: a normal (n) gira em passos de 90° em torno do eixo.
    # 180° tem de ser o OPOSTO de 0° (pula para o outro lado), por isso o
    # fator (−1) nos lados ímpares.
    if w.length() > 1e-9 and abs(w.z()) < 0.9:
        n0 = QVector3D(0, 0, 1)
    else:
        n0 = _un(QVector3D(1, 0, 0) -
                 w * QVector3D.dotProduct(QVector3D(1, 0, 0), w))
    k = int(lado) % 4
    if k == 0:
        n = n0
    elif k == 1:
        n = _un(QVector3D.crossProduct(w, n0))
    elif k == 2:
        n = -n0
    else:
        n = -_un(QVector3D.crossProduct(w, n0))

    # PERFIL MEDIDO NO EIXO que o usuário desenhou no IngeTrazo (DN32):
    # bocas retas, subida suave, coroa arredondada e descida espelhada.
    # Aqui ele é aplicado ponto a ponto, CENTRADO em N — nada de adivinhar
    # arcos: a peça sai igual ao desenho e só muda de escala.
    novo_perfil = _perfil_do_dn(dn)
    x_meio = PERFIL_A_MM / 1000.0 * (A / (PERFIL_A_MM / 1000.0))
    pontos = []
    for px, pz in novo_perfil:
        # o perfil vem de 0..2A; centra em N (que é o meio do vão)
        pontos.append(N + w * (px - x_meio) + n * pz)
    # simplifica: tira pontos repetidos
    limpos = []
    for p in pontos:
        if not limpos or (p - limpos[-1]).length() > 1e-6:
            limpos.append(p)
    pts = [(p.x(), p.y(), p.z()) for p in limpos]
    faces = list(_sweep_oca(pts, r, esp, lados) or [])
    for f in faces:
        m.add_face(list(reversed(f)))
    _suavizar_curto(m, w, r, ANG_SUAVE)
    for ponta in (limpos[0], limpos[-1]):
        dentro = ponta + w * (1.0 if ponta is limpos[0] else -1.0)
        s = _soquete(ponta, dentro, rs, cs, esp, lados)
        if s:
            for f in s:
                m.add_face(list(reversed(f)))
    _suavizar_tudo(m)
    return m


def inserir_transposicao(viewport, grupo, ponto, dn=None, desnivel=None,
                         lado: int = 0):
    """Insere a curva de transposição no eixo, como o registro. 1 undo."""
    from core.group import Group
    from core.history import SnapshotImport

    ext = getattr(grupo, "ext", None)
    if not (isinstance(ext, dict) and isinstance(ext.get(KEY), dict)):
        return None
    d = ext[KEY]
    if "peca" in d or "registro" in d or "luva" in d:
        return None
    dn_reg = int(dn or d.get("dn") or 25)
    trechos = trechos_do_ramal(d)
    # acha o trecho e a direção sob o ponto
    P = QVector3D(*ponto)
    melhor = None
    for t in trechos:
        a, b = QVector3D(*t["a"]), QVector3D(*t["b"])
        v = b - a
        L = v.length()
        if L < 1e-9:
            continue
        u = v / L
        s = max(0.0, min(L, QVector3D.dotProduct(P - a, u)))
        q = a + u * s
        dd = (P - q).length()
        if melhor is None or dd < melhor[0]:
            melhor = (dd, t, q, u)
    if melhor is None or melhor[0] > 0.15:
        return None
    _dd, t, q, u = melhor
    cotas = _curva_transposicao(dn_reg)
    A = cotas["A"]
    novos = []
    for tr in trechos:
        if tr is not t:
            novos.append(tr)
            continue
        a, b = QVector3D(*tr["a"]), QVector3D(*tr["b"])
        L = (b - a).length()
        s = max(0.0, min(L, QVector3D.dotProduct(q - a, u)))
        if s < A * 1.2 or (L - s) < A * 0.6:
            return None
        p_ini = q - u * A
        p_fim = q + u * A
        novos.append({"a": tuple(tr["a"]), "b": _tu(p_ini), "dn": tr["dn"]})
        novos.append({"a": _tu(p_fim), "b": tuple(tr["b"]), "dn": tr["dn"]})

    novo: dict = {}

    def mutate(sc):
        novo_ext = dict(d)
        novo_ext["trechos"] = [{"a": list(x["a"]), "b": list(x["b"]),
                                "dn": x["dn"]} for x in novos]
        novo_ext["transposicoes"] = list(d.get("transposicoes") or []) + [{
            "dn": dn_reg, "no": _tu(q), "dir": [u.x(), u.y(), u.z()],
            "desnivel": desnivel or cotas["h"], "lado": int(lado),
            "versao": 1}]
        grupo.ext = {KEY: novo_ext}
        mesh = gerar_curva_transposicao(q, u, dn_reg, lado=lado)
        g = Group(mesh, name=f"{nome_peca('transposicao')} DN{dn_reg} · "
                             f"{d.get('ramal') or grupo.name}")
        g.ext = {KEY: {"transposicao": {
            "dn": dn_reg, "no": _tu(q), "dir": [u.x(), u.y(), u.z()],
            "desnivel": desnivel or cotas["h"], "lado": int(lado),
            "versao": 1}}}
        try:
            g.material = dict(grupo.material or {})
        except Exception:  # noqa: BLE001
            pass
        try:
            g.layer = grupo.layer
        except Exception:  # noqa: BLE001
            pass
        try:
            g.ifc = {"class": "IfcPipeFitting",
                     "name": f"{nome_peca('transposicao')} DN{dn_reg}"}
        except Exception:  # noqa: BLE001
            pass
        try:
            grupo.children.append(g)
        except Exception:  # noqa: BLE001
            sc.groups.append(g)
        novo["g"] = g
        regerar_tubos(sc)

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    return novo.get("g")


def _tu(v) -> tuple:
    return (v.x(), v.y(), v.z()) if not isinstance(v, tuple) else v


def _flash(viewport, texto: str) -> None:
    fn = getattr(viewport, "flash_status", None)
    if callable(fn):
        try:
            fn(texto, 4000)
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------------------
# Tubular sobre linhas já desenhadas
# ---------------------------------------------------------------------------

#: Quanto duas pontas de aresta podem diferir e ainda serem o mesmo nó.
_SOLD_TOL = 1e-4


def _pontos(edge):
    """As duas pontas de uma aresta como tuplas (x, y, z)."""
    a, b = edge.a, edge.b
    return (a.x(), a.y(), a.z()), (b.x(), b.y(), b.z())


def _arestas_soltas(scene) -> list:
    """As arestas de geometria SOLTA que servem como LINHA DE APOIO.

    Cuidado que custou um bug: as arestas que delimitam uma face também
    estão na lista de arestas da malha. Uma linha de apoio desenhada "livre"
    tem ``faces`` vazio; a borda de um triângulo tem 1 ou 2. Se incluirmos as
    bordas, um clique sobre um L desenhado ao lado de uma face pega o
    PERÍMETRO INTEIRO da face (o ciclo fechado), e o eixo vira um laço de
    15 m em vez do caminho de 9 m — foi o que aconteceu na v0.6.

    Então: só entram arestas sem face nenhuma. Quem quer tubular a borda de
    uma face deve antes converter/duplicar em linhas (ou a extensão pode
    ganhar isso depois, com um comando explícito).
    """
    m = None
    try:
        m = scene.loose_mesh
    except Exception:  # noqa: BLE001
        m = getattr(scene, "mesh", None)
    if m is None:
        return []
    saida = []
    for e in (getattr(m, "edges", None) or ()):
        if not _eh_aresta(e):
            continue
        try:
            if getattr(e, "faces", None):
                continue        # borda de face, não linha de apoio
        except Exception:  # noqa: BLE001
            pass
        saida.append(e)
    return saida


def _caminho_na_linha(viewport, ponto, ja_feitos) -> list:
    """Os nós do caminho desenhado que passa pelo ponto clicado.

    Estratégia: das arestas soltas do documento, escolhe a que CONTÉM o
    ponto clicado (dentro da tolerância de solda) ou a mais próxima dele.
    Dessa aresta semeia o encadeamento (``_cadeias``) e devolve o caminho,
    já orientado para começar na extremidade mais perto do que o usuário já
    traçou a este eixo — assim os trechos se emendam na ordem certa.

    ``ja_feitos`` são os nós já acumulados no eixo em curso; servem para
    escolher a ponta de entrada do caminho, não para excluir nada.

    Devolve [] quando não há nada por perto, e o chamador cai no traçado
    livre.
    """
    arestas = _arestas_soltas(viewport.scene)
    if not arestas:
        return []
    px, py, pz = ponto.x(), ponto.y(), ponto.z()

    def dist_ao_segmento(e):
        a, b = e.a, e.b
        ax, ay, az = a.x(), a.y(), a.z()
        bx, by, bz = b.x(), b.y(), b.z()
        dx, dy, dz = bx - ax, by - ay, bz - az
        dd = dx * dx + dy * dy + dz * dz
        if dd < 1e-12:
            return ((px - ax) ** 2 + (py - ay) ** 2 + (pz - az) ** 2) ** 0.5
        t = ((px - ax) * dx + (py - ay) * dy + (pz - az) * dz) / dd
        t = max(0.0, min(1.0, t))
        cx, cy, cz = ax + dx * t, ay + dy * t, az + dz * t
        return ((px - cx) ** 2 + (py - cy) ** 2 + (pz - cz) ** 2) ** 0.5

    # A aresta semeada: a mais próxima do clique. A tolerância é generosa
    # (5 cm) porque o snap já pousou o ponto NA linha quando o usuário mira
    # direito; ela só existe para o clique a esmo não sequestrar uma linha
    # distante.
    melhor, melhor_d = None, 1e9
    for e in arestas:
        d = dist_ao_segmento(e)
        if d < melhor_d:
            melhor, melhor_d = e, d
    if melhor is None or melhor_d > 0.05:
        return []

    # A partir da aresta semeada, pega o conjunto conectado a ela.
    _ignora, _p0, _p1 = None, None, None
    grupo = [melhor]
    vistas = {id(melhor)}
    fila = [melhor]
    while fila:
        atual = fila.pop()
        pontas = {_chave(_pontos(atual)[0]), _chave(_pontos(atual)[1])}
        for e in arestas:
            if id(e) in vistas:
                continue
            ka, kb = (_chave(_pontos(e)[0]), _chave(_pontos(e)[1]))
            if ka in pontas or kb in pontas:
                vistas.add(id(e))
                grupo.append(e)
                fila.append(e)

    componentes = _cadeias(grupo)
    if not componentes:
        return []

    # O componente que contém a aresta semeada (só há um: o BFS já partiu
    # dela, então basta escolher pelo nó).
    alvo = componentes[0]
    for c in componentes:
        ks = {_chave(p) for p in c["nos"]}
        if _chave(_pontos(melhor)[0]) in ks:
            alvo = c
            break
    alvo = list(alvo["nos"])

    # Orienta: começa na ponta mais próxima do último nó já traçado, para o
    # eixo emendar em vez de cruzar.
    if ja_feitos:
        ult = ja_feitos[-1]
        d0 = ((alvo[0][0] - ult[0]) ** 2 + (alvo[0][1] - ult[1]) ** 2
              + (alvo[0][2] - ult[2]) ** 2) ** 0.5
        d1 = ((alvo[-1][0] - ult[0]) ** 2 + (alvo[-1][1] - ult[1]) ** 2
              + (alvo[-1][2] - ult[2]) ** 2) ** 0.5
        if d1 < d0:
            alvo = list(reversed(alvo))

    # Evita repetir o nó de emenda (o último já traçado é o primeiro do
    # caminho): dois pontos iguais criam um trecho de comprimento zero.
    if ja_feitos and _chave(alvo[0]) == _chave(ja_feitos[-1]):
        alvo = alvo[1:]
    return [tuple(p) for p in alvo]


def _cadeias(arestas) -> list:
    """Agrupa uma lista de arestas em COMPONENTES CONEXOS — cada um é um ramal.

    Mudança de conceito (v0.8): antes um ramal era um *caminho linear* e
    toda bifurcação o partia em dois. Errado: um ramal de água fria que sai
    para o lavatório e para a caixa acoplada é UM ramal com um tê dentro, e
    o usuário desenha exatamente isso.

    Agora o ramal é a **árvore de trechos conexos**: todas as arestas que se
    tocam por uma ponta formam um ramal, tenha quantas bifurcações tiver.
    A geometria continua sendo traçada como polilinhas (e é o que o
    IngeTrazo desenha), mas os *nós* são compartilhados — é deles que a
    contagem de peças sai.

    Devolve uma lista de ``{"nos", "arestas"}``; ``nos`` é a lista de pontos
    de um percurso que cobre todas as arestas (DFS), para a geometria do
    tubo, e ``arestas`` guarda os trechos para a análise de peças.
    """
    if not arestas:
        return []
    # grafo por nó arredondado
    adj: dict = {}
    for e in arestas:
        p0, p1 = _pontos(e)
        k0, k1 = _chave(p0), _chave(p1)
        adj.setdefault(k0, []).append((e, k1))
        adj.setdefault(k1, []).append((e, k0))

    vistas: set = set()
    componentes: list = []

    for e0 in arestas:
        if id(e0) in vistas:
            continue
        # BFS pelo componente conexo
        comp_edges: list = []
        comp_nos: set = set()
        fila = [e0]
        vistas.add(id(e0))
        while fila:
            e = fila.pop()
            comp_edges.append(e)
            p0, p1 = _pontos(e)
            k0, k1 = _chave(p0), _chave(p1)
            comp_nos.add(k0)
            comp_nos.add(k1)
            for k, lista in ((k0, adj[k0]), (k1, adj[k1])):
                for (outra, _kf) in lista:
                    if id(outra) not in vistas:
                        vistas.add(id(outra))
                        fila.append(outra)
        # Percurso para a geometria: DFS a partir de uma PONTA (grau 1) do
        # componente, para o tubo sair numa ordem que acompanha o desenho.
        grau = {k: len(adj[k]) for k in comp_nos}
        pontas = [k for k in comp_nos if grau[k] == 1]
        inicio = pontas[0] if pontas else next(iter(comp_nos))
        ponto_de = {}
        for e in comp_edges:
            p0, p1 = _pontos(e)
            ponto_de.setdefault(_chave(p0), p0)
            ponto_de.setdefault(_chave(p1), p1)
        usadas: set = set()
        nos: list = [ponto_de[inicio]]

        def dfs(k, profundidade=0):
            """Percurso em profundidade; cada braço é um trecho contíguo."""
            if profundidade > 200:
                return
            for (e, kf) in adj[k]:
                if id(e) in usadas:
                    continue
                usadas.add(id(e))
                nos.append(ponto_de[kf])
                dfs(kf, profundidade + 1)
                if nos[-1] != ponto_de[k]:
                    # volta para o nó de bifurcação antes de tomar o próximo
                    # braço: o percurso precisa ser contíguo para a geometria
                    nos.append(ponto_de[k])

        dfs(inicio)
        componentes.append({"nos": nos, "arestas": comp_edges,
                            "graus": grau,
                            "trechos": trechos_unicos(nos)})
    return componentes


def _eh_aresta(obj) -> bool:
    """Se ``obj`` pode ser lido como aresta (tem duas pontas com x/y/z).

    Teste ESTRUTURAL, não por nome de classe: as arestas do IngeTrazo são
    ``core.mesh.Edge``, mas o viewport também entrega pseudo-arestas e o
    teste não deve depender de importar o tipo da versão certa. Arestas de
    face (as bordas de um triângulo) não aparecem na seleção; o que aparece
    são arestas soltas, que é o que queremos.
    """
    a = getattr(obj, "a", None)
    b = getattr(obj, "b", None)
    if a is None or b is None:
        return False
    return all(hasattr(p, c) for p in (a, b) for c in ("x", "y", "z"))


def _nome_ramal(scene, sis: str) -> str:
    """O próximo nome de ramal livre, no IDIOMA ativo.

    O sistema já está na camada e nos dados, então o ramal se chama
    «Ramal 1» / «Ramal 1» (es: «Ramal 1») / «Run 1». O nome vai para a
    árvore do IngeTrazo e para o orçamento — um usuário em inglês não deve
    ver «Ramal 3» no projeto dele.
    """
    prefixo = {"pt": "Ramal", "es": "Ramal", "en": "Run"}.get(_idioma,
                                                              "Ramal")
    usados = set()
    try:
        for g in scene.groups:
            ext = getattr(g, "ext", None)
            if isinstance(ext, dict) and isinstance(ext.get(KEY), dict):
                r = ext[KEY].get("ramal")
                if r:
                    usados.add(str(r))
    except Exception:  # noqa: BLE001 — host sem grupos
        pass
    n = 1
    while f"{prefixo} {n}" in usados:
        n += 1
    return f"{prefixo} {n}"


def tubular_sobre_linhas(viewport, sis: str, dn: int, arestas=None):
    """Cria tubos sobre as linhas selecionadas, em vez de traçar à mão.

    Por que isso existe: no fluxo real o eixo já está desenhado — veio do
    DWG, do projeto estrutural ou de uma prancha de arquitetura. Redesenhar
    cada trecho à mão é onde o tempo se perde. Aqui as linhas viram os EIXOS
    e cada caminho contínuo vira um tubo, com a mesma geometria, camada e
    classificação IFC do traçado manual.

    A seleção é lida de ``scene.selection`` (o usuário seleciona as linhas
    antes de rodar o comando) ou vem em ``arestas``, para o painel passar
    direto. Só entram objetos ``Edge`` de geometria solta.
    """
    from core.history import SnapshotImport
    from core.group import Group

    scene = viewport.scene
    if arestas is None:
        arestas = list(getattr(scene, "selection", None) or ())
    # Só LINHAS DE APOIO: aresta sem face. As bordas que delimitam uma face
    # (o perímetro de um triângulo, o contorno de uma parede) estão na
    # seleção quando o usuário seleciona uma face — e tubular o contorno de
    # uma parede não é o que ele pediu. O mesmo filtro do traçado por clique.
    arestas = [e for e in arestas
               if _eh_aresta(e) and not getattr(e, "faces", None)]
    if not arestas:
        _flash(viewport, tr("m_selecione_linhas"))
        return []

    componentes = _cadeias(arestas)
    if not componentes:
        _flash(viewport, tr("m_sem_ramal"))
        return []

    feitos = []

    def mutate(sc):
        for comp_obj in componentes:
            nos = [tuple(p) for p in comp_obj["nos"]]
            # Comprimento e trechos a partir do GRAFO, não do percurso:
            # o percurso de ida-e-volta dobraria o comprimento.
            trechos = [{"a": tuple(a), "b": tuple(b), "dn": int(dn)}
                       for a, b in (comp_obj.get("trechos")
                                    or trechos_unicos(nos))]
            comp = comprimento_trechos(trechos)
            if comp <= 1e-6:
                continue
            mesh = _por_tubo(nos, sis, dn, trechos)   # já suaviza, trecho a trecho
            if not mesh.faces:
                continue
            ramal = _nome_ramal(sc, sis)
            # O nome curto do ramal («Ramal 3») fica nos dados e na camada;
            # o do grupo leva o sistema na frente, porque no Browser, lado a
            # lado com o esgoto, um «Ramal 3» solto não diz de que sistema é.
            rotulo = f"{nome_sistema(sis)} · {ramal}"
            # UM GRUPO por ramal, com a geometria DIRETO nele.
            #
            # Não usar ``container.adopt([tubo])``: o ``adopt`` garante que
            # "um grupo que possui placements é sempre uma instância" e
            # atribui um ``xform``. Isso transforma o RAMAL em componente,
            # cujas cópias compartilham a malha — errado para tubulação, e
            # a origem de o ramal "não aparecer" como esperado no Browser.
            # Um grupo simples, com a malha dentro, é o que o usuário vê
            # como um ramal: uma linha na árvore, que abre e mostra a
            # tubulação.
            g = Group(mesh, name=f"{rotulo} — DN{dn}")
            g.ext = {KEY: {"sistema": sis, "dn": int(dn),
                           "nos": [list(n) for n in nos],
                           "trechos": [{"a": list(t["a"]), "b": list(t["b"]),
                                        "dn": t["dn"]} for t in trechos],
                           "comprimento": round(comp, 4),
                           "ramal": ramal, "peca_bifurcacao": "Y",
                           "versao": 4}}
            try:
                g.material = {"color": _cor(sis)[:3], "opacity": 1.0}
            except Exception:  # noqa: BLE001
                pass
            try:
                g.layer = _garantir_camada_ramal(sc, sis, ramal)
            except Exception:  # noqa: BLE001
                pass
            try:
                g.ifc = {"class": SISTEMAS[sis]["ifc"],
                         "name": f"{rotulo} DN{dn}"}
            except Exception:  # noqa: BLE001
                pass
            sc.groups.append(g)
            feitos.append(g)

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    if feitos:
        total = 0.0
        for g in feitos:
            d = (g.ext or {}).get(KEY, {}) if isinstance(g.ext, dict) else {}
            total += float(d.get("comprimento", 0.0) or 0.0)
        nomes = ", ".join(g.name for g in feitos[:4])
        if len(feitos) > 4:
            nomes += f" e mais {len(feitos) - 4}"
        _flash(vp, tr("m_ramais", n=len(feitos), total=f"{total:.2f}", nomes=nomes))
    else:
        _flash(vp, tr("m_nenhum_tubo"))
    return feitos


# ---------------------------------------------------------------------------
# Criar o tubo no documento (uma etapa de desfazer)
# ---------------------------------------------------------------------------

def criar_tubo(viewport, nos, sis: str, dn: int):
    """Cria UM RAMAL a partir do eixo traçado. Uma etapa de desfazer.

    Mesma estrutura do «tubular sobre linhas»: um grupo com a malha dentro,
    nomeado «Água fria · Ramal 3 — DN25», numa camada própria do ramal e com
    classificação IFC. Os dois caminhos (traçar e tubular) produzem, assim,
    exatamente o mesmo tipo de objeto — o que mantém o orçamento e o IFC
    consistentes, venha o ramal de onde vier.
    """
    from core.history import SnapshotImport
    from core.group import Group

    trechos = [{"a": tuple(a), "b": tuple(b), "dn": int(dn)}
               for a, b in trechos_unicos(nos)]
    comp = comprimento_trechos(trechos)
    criado = {}

    def mutate(scene):
        mesh = _por_tubo(nos, sis, dn, trechos)   # já suaviza, trecho a trecho
        if not mesh.faces:
            return
        ramal = _nome_ramal(scene, sis)
        rotulo = f"{nome_sistema(sis)} · {ramal}"
        g = Group(mesh, name=f"{rotulo} — DN{dn}")
        g.ext = {KEY: {"sistema": sis, "dn": int(dn),
                       "nos": [list(n) for n in nos],
                       "trechos": [{"a": list(t["a"]), "b": list(t["b"]),
                                    "dn": t["dn"]} for t in trechos],
                       "comprimento": round(comp, 4),
                       "ramal": ramal, "peca_bifurcacao": "Y", "versao": 4}}
        try:
            g.material = {"color": _cor(sis)[:3], "opacity": 1.0}
        except Exception:  # noqa: BLE001 — material é opcional
            pass
        try:
            g.layer = _garantir_camada_ramal(scene, sis, ramal)
        except Exception:  # noqa: BLE001 — host sem camadas
            pass
        try:
            g.ifc = {"class": SISTEMAS[sis]["ifc"],
                     "name": f"{rotulo} DN{dn}"}
        except Exception:  # noqa: BLE001 — host sem BIM
            pass
        scene.groups.append(g)
        criado["g"] = g

    vp = viewport
    vp.history.execute(SnapshotImport(mutate))
    notify = getattr(vp, "notify_scene_changed", None)
    if callable(notify):
        notify()
    vp.update()
    g = criado.get("g")
    if g is not None:
        _flash(vp, tr("m_ramal_criado", nome=g.name, comp=f"{comp:.2f}"))
    return g


# ---------------------------------------------------------------------------
# Painel
# ---------------------------------------------------------------------------

def ramais_selecionados(scene) -> set:
    """Os nomes curtos dos ramais selecionados («Ramal 7»).

    A seleção pode ser o GRUPO do ramal (nome longo, «Água fria · Ramal 7 —
    DN40»), uma peça, ou qualquer objeto com ``ext.hidraulica.ramal``.
    Comparar só o nome do objeto não achava nada — por isto o botão
    «Materializar juntas» parecia não funcionar com ramais selecionados.
    """
    sel: set = set()
    try:
        objetos = list(getattr(scene, "selection", None) or ())
    except Exception:  # noqa: BLE001
        return sel
    for o in objetos:
        e = getattr(o, "ext", None)
        if isinstance(e, dict) and isinstance(e.get(KEY), dict):
            d = e[KEY]
            r = d.get("ramal")
            if r:
                sel.add(str(r))
            p = d.get("peca")
            if isinstance(p, dict):
                for r in (p.get("ramais") or []):
                    if r:
                        sel.add(str(r))
        n = getattr(o, "name", "")
        if n:
            sel.add(str(n))
    return sel


def _eh_peca(o) -> bool:
    e = getattr(o, "ext", None)
    return (isinstance(e, dict) and isinstance(e.get(KEY), dict)
            and bool(e[KEY].get("peca")))


def _centro_do_grupo(g) -> tuple:
    """Centro dos vértices de um grupo (conta como está na cena)."""
    m = getattr(g, "mesh", None)
    vs = list(getattr(m, "vertices", None) or [])
    if not vs:
        return (0.0, 0.0, 0.0)
    n = float(len(vs))
    return (sum(v.position.x() for v in vs) / n,
            sum(v.position.y() for v in vs) / n,
            sum(v.position.z() for v in vs) / n)


def pecas_da_selecao(viewport) -> list:
    """As peças da seleção — MESMO com elas dentro do grupo do ramal.

    As peças são FILHAS do ramal, então clicar numa peça na viewport
    seleciona o RAMAL: ``scene.selection`` não traz a peça. Aqui:

    1. peças selecionadas diretamente (seleção na árvore, dentro do grupo);
    2. senão, os filhos-peça dos grupos selecionados;
    3. se o ramal tem várias peças, a mais próxima do centro do GRUPO (a
       que o usuário está olhando), para a escolha ser determinística.
    """
    import math

    scene = viewport.scene
    brutos = list(getattr(scene, "selection", None) or ())

    diretas = [o for o in brutos if _eh_peca(o)]
    if diretas:
        return diretas

    filhos = [c for o in brutos
              for c in (getattr(o, "children", None) or []) if _eh_peca(c)]
    if not filhos:
        return []

    ref = _centro_do_grupo(brutos[0]) if brutos else (0.0, 0.0, 0.0)
    filhos.sort(key=lambda g: math.dist(_centro_do_grupo(g), ref))
    return filhos


def peca_mais_perto(viewport, ponto) -> object | None:
    """A peça cujo nó está mais perto de ``ponto`` (metros, mundo)."""
    import math

    scene = viewport.scene
    melhor = None

    def anda(gs, prof=0):
        nonlocal melhor
        for g in gs:
            e = getattr(g, "ext", None)
            if (isinstance(e, dict) and isinstance(e.get(KEY), dict)
                    and e[KEY].get("peca")):
                no = e[KEY]["peca"].get("no")
                if no:
                    dd = math.dist(tuple(ponto), tuple(no))
                    if melhor is None or dd < melhor[0]:
                        melhor = (dd, g)
            if prof < 6:
                anda(getattr(g, "children", None) or [], prof + 1)

    anda(list(getattr(scene, "groups", None) or []))
    return melhor[1] if melhor else None


class HidraulicaPanel(QWidget):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        # O painel é MONTADO de novo quando o idioma muda (`_reconstruir`):
        # os textos aparecem na construção, então trocar só a variável de
        # idioma não mudava nada na tela.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._outer = outer
        self._montar()
        _Estado.painel = self

    def _montar(self) -> None:
        """Cria o conteúdo do painel no idioma ativo."""
        app = self.app
        # Todo o conteúdo vai dentro de uma área com ROLAGEM: sem ela, quando
        # a lista de tubos/juntas cresce, os botões de baixo ficam fora da
        # área visível e não há como alcançá-los.
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(10, 10, 10, 10)
        self.scroll.setWidget(holder)
        self._outer.addWidget(self.scroll)

        # Título
        titulo = QLabel(tr("titulo", versao=VERSAO))
        f = titulo.font()
        f.setBold(True)
        titulo.setFont(f)
        lay.addWidget(titulo)

        # ===== IDIOMA =====
        # O IngeTrazo manda (é o idioma dele), mas aqui dá para trocar sem
        # reiniciar — útil para quem quer ver a planta no idioma do cliente.
        linha_idioma = QHBoxLayout()
        linha_idioma.addWidget(QLabel(tr("idioma")))
        self.cmb_idioma = QComboBox()
        for cod, nome in (("pt", "Português"), ("es", "Español"),
                          ("en", "English")):
            self.cmb_idioma.addItem(nome, cod)
        self.cmb_idioma.setToolTip(tr("idioma_dica"))
        i = self.cmb_idioma.findData(_idioma)
        if i >= 0:
            self.cmb_idioma.setCurrentIndex(i)
        self.cmb_idioma.currentIndexChanged.connect(
            lambda: self._reconstruir(self.cmb_idioma.currentData()))
        linha_idioma.addWidget(self.cmb_idioma, 1)
        lay.addLayout(linha_idioma)

        # ===== INSTRUÇÕES (no alto: é o que se lê primeiro) =====
        self.guia = QLabel(tr("guia"))
        self.guia.setWordWrap(True)
        self.guia.setStyleSheet(
            "QLabel { background:#f3f6f9; border:1px solid #d8e0e8;"
            " border-radius:6px; padding:8px; color:#33414f; }")
        lay.addWidget(self.guia)

        self.dica = QLabel("")
        self.dica.setWordWrap(True)
        lay.addWidget(self.dica)

        # ===== 1 · CRIAR TUBULAÇÃO =====
        secao_t, lay_t = self._secao(tr("s1"), "hid.tubos")

        lay_t.addWidget(QLabel(tr("sistema_dn")))
        self.cmb = QComboBox()
        for k, v in SISTEMAS.items():
            self.cmb.addItem(f"{nome_sistema(k)} ({k})", k)
        self.cmb.setCurrentIndex(0)
        self.cmb.currentIndexChanged.connect(self._trocar_sistema)
        lay_t.addWidget(self.cmb)

        lay_t.addWidget(QLabel(tr("dn_mm")))
        self.dn = QComboBox()
        self.dn.currentIndexChanged.connect(self._trocar_dn)
        lay_t.addWidget(self.dn)
        self._trocar_sistema()

        self.bt_linhas = QPushButton(tr("bt_linhas"))
        self.bt_linhas.setToolTip(
            "SELECIONE as linhas de eixo na viewport e clique aqui. Cada "
            "caminho contínuo vira um RAMAL. Sem seleção, usa as linhas "
            "visíveis do documento.")
        self.bt_linhas.clicked.connect(self._tubular_linhas)
        lay_t.addWidget(self.bt_linhas)

        self.bt_desenhar = QPushButton(tr("bt_seguir"))
        self.bt_desenhar.setToolTip(
            "Clique um ponto de snap (ponta, meio ou cruzamento) sobre uma "
            "linha já desenhada: o eixo segue esse caminho. Enter cria o "
            "ramal.")
        self.bt_desenhar.clicked.connect(self._desenhar_sobre_linha)
        lay_t.addWidget(self.bt_desenhar)

        bt_mod = QPushButton(tr("bt_aplicar"))
        bt_mod.setToolTip(
            "Selecione um ou mais grupos de ramal no navegador e clique aqui: "
            "o sistema e o DN mudam para todos, e o tubo é regenerado.")
        bt_mod.clicked.connect(self._aplicar_sistema_dn)
        lay_t.addWidget(bt_mod)
        lay.addWidget(secao_t)

        # ===== 2 · JUNTAS (criar e substituir) =====
        secao_j, lay_j = self._secao(tr("s2"), "hid.juntas")

        self.btn_materializar = QPushButton(tr("bt_materializar"))
        self.btn_materializar.setToolTip(
            "Cria as peças detectadas. Com ramais selecionados, só neles; "
            "sem seleção, em todos.")
        self.btn_materializar.clicked.connect(self._materializar)
        lay_j.addWidget(self.btn_materializar)

        self.btn_regenerar = QPushButton(tr("bt_regenerar"))
        self.btn_regenerar.setToolTip(
            "Apaga as peças materializadas e as refaz com a geometria atual "
            "(útil depois de mudar o catálogo). Uma etapa de desfazer.")
        self.btn_regenerar.clicked.connect(self._regenerar)
        lay_j.addWidget(self.btn_regenerar)

        self.btn_alternativas = QPushButton(tr("bt_alternativas"))
        self.btn_alternativas.setToolTip(
            "Selecione o RAMAL (ou a peça) e clique: mostra outras peças que "
            "servem no mesmo ponto (joelho 90 ↔ curva 90, tê ↔ Y). A troca é "
            "1 etapa de desfazer.")
        self.btn_alternativas.clicked.connect(self._alternativas)
        lay_j.addWidget(self.btn_alternativas)

        # bifurcação: escolha POR RAMAL (Y x tê), dentro da seção de juntas
        linha_bif = QHBoxLayout()
        linha_bif.addWidget(QLabel(tr("bifurcacao")))
        self.cmb_bif = QComboBox()
        self.cmb_bif.addItem(tr("bif_y"), "Y")
        self.cmb_bif.addItem(tr("bif_te"), "TE")
        self.cmb_bif.setToolTip(
            "Peça usada onde o ramal se bifurca. Y é o padrão para esgoto e "
            "pluvial; use tê na ventilação. Aplica ao ramal selecionado.")
        self.cmb_bif.currentIndexChanged.connect(self._trocar_bifurcacao)
        linha_bif.addWidget(self.cmb_bif, 1)
        lay_j.addLayout(linha_bif)
        lay.addWidget(secao_j)

        # ===== 3 · INSERIR PEÇA NO EIXO =====
        secao_p, lay_p = self._secao(tr("s3"), "hid.inserir")

        lay_p.addWidget(QLabel(tr("registro")))
        self.cmb_reg = QComboBox()
        for k, v in REGISTROS.items():
            self.cmb_reg.addItem(nome_registro(k), k)
        self.cmb_reg.setCurrentIndex(1)          # esfera
        self.cmb_reg.currentIndexChanged.connect(self._trocar_registro)
        lay_p.addWidget(self.cmb_reg)

        lay_p.addWidget(QLabel(tr("lado_manopla")))
        self.cmb_lado = QComboBox()
        for i, rot in enumerate(("0°", "90°", "180°", "270°")):
            self.cmb_lado.addItem(rot, i)
        self.cmb_lado.currentIndexChanged.connect(self._trocar_lado)
        lay_p.addWidget(self.cmb_lado)

        lay_p.addWidget(QLabel(tr("acabamento")))
        self.cmb_acab = QComboBox()
        self.cmb_acab.addItem(tr("com_acab"), True)
        self.cmb_acab.addItem(tr("sem_acab"), False)
        self.cmb_acab.currentIndexChanged.connect(self._trocar_acab)
        lay_p.addWidget(self.cmb_acab)

        lay_p.addWidget(QLabel(tr("fixacao")))
        self.cmb_fix = QComboBox()
        self.cmb_fix.addItem(tr("roscavel"), "roscavel")
        self.cmb_fix.addItem(tr("soldavel"), "soldavel")
        self.cmb_fix.currentIndexChanged.connect(self._trocar_fix)
        lay_p.addWidget(self.cmb_fix)

        self.bt_registro = QPushButton(tr("bt_registro"))
        self.bt_registro.setToolTip(
            "Depois de clicar, clique sobre o eixo do ramal: o registro parte "
            "o trecho e ocupa o vão (o tubo recua meia peça de cada lado).")
        self.bt_registro.clicked.connect(self._inserir_registro)
        lay_p.addWidget(self.bt_registro)

        self.bt_transp = QPushButton(tr("bt_transp"))
        self.bt_transp.setToolTip(
            "Clique sobre o eixo: a curva de transposição parte o trecho e "
            "faz o «pulo» (desvio), como um registro. Cotas do fabricante.")
        self.bt_transp.clicked.connect(self._inserir_transposicao)
        lay_p.addWidget(self.bt_transp)

        self.cmb_transp = QComboBox()
        for k, v in TRANSPOSICAO.items():
            self.cmb_transp.addItem(f"Bitola {v['D']} mm", k)
        lay_p.addWidget(self.cmb_transp)

        lay_p.addWidget(QLabel(tr("lado_transp")))
        self.cmb_transp_lado = QComboBox()
        for i, rot in enumerate(("0°", "90°", "180°", "270°")):
            self.cmb_transp_lado.addItem(rot, i)
        self.cmb_transp_lado.setToolTip(
            "Gira o plano do «pulo» em passos de 90°, como a manopla do "
            "registro. 0° sobe em Z.")
        lay_p.addWidget(self.cmb_transp_lado)

        # ===== CAIXAS =====
        lay_p.addWidget(QLabel(tr("caixa")))
        self.cmb_caixa_tipo = QComboBox()
        for k, v in CAIXAS.items():
            # A girafável NÃO aparece na lista: ela não é um tipo à parte
            # para o usuário escolher — é a própria caixa sifonada que ele
            # insere (o «girafável» é característica do modelo, não uma
            # opção a mais na tela).
            if k == "sifonada_giravel":
                continue
            self.cmb_caixa_tipo.addItem(nome_caixa(k), k)
        self.cmb_caixa_tipo.currentIndexChanged.connect(
            self._trocar_tipo_caixa)
        lay_p.addWidget(self.cmb_caixa_tipo)

        self.cmb_caixa_bitola = QComboBox()
        self.cmb_caixa_bitola.setToolTip(
            "Bitola da caixa. Se você desenhar um CÍRCULO no local, a bitola "
            "sai do diâmetro dele — não precisa escolher aqui.")
        lay_p.addWidget(self.cmb_caixa_bitola)
        self._trocar_tipo_caixa()

        self.bt_caixa = QPushButton(tr("bt_caixa"))
        self.bt_caixa.setToolTip(
            tr("m_caixa_clique"))
        self.bt_caixa.clicked.connect(lambda: self._inserir_caixa())
        lay_p.addWidget(self.bt_caixa)
        lay.addWidget(secao_p)

        # ===== 4 · LISTAS E ORÇAMENTO =====
        secao_l, lay_l = self._secao(tr("s4"), "hid.listas")

        self.btn_lista = QPushButton(tr("bt_lista"))
        self.btn_lista.setToolTip(
            "Gera orcamento_hidraulico.json e .csv NA PASTA DO .igz: tubos por "
            "DN (com nº de barras de 6 m), peças, registros e luvas, por "
            "sistema e por ramal. Alimenta o orçamento e o HTML.")
        self.btn_lista.clicked.connect(lambda: _salvar_lista(self.app))
        lay_l.addWidget(self.btn_lista)

        self.btn_pdf = QPushButton(tr("bt_pdf"))
        self.btn_pdf.setToolTip(
            "Grava lista_materiais.pdf (A4 paisagem) na mesma pasta do .igz, "
            "junto com o JSON/CSV.")
        self.btn_pdf.clicked.connect(lambda: _salvar_pdf(self.app))
        lay_l.addWidget(self.btn_pdf)
        lay.addWidget(secao_l)

        # ===== RESUMO (dobrável) =====
        secao_r, lay_r = self._secao(tr("sr"), "hid.resumo")
        lay_r.addWidget(QLabel(tr("tubos_doc")))
        self.lista = QLabel("—")
        self.lista.setWordWrap(True)
        lay_r.addWidget(self.lista)

        self.resumo = QLabel("")
        self.resumo.setWordWrap(True)
        lay_r.addWidget(self.resumo)

        lay_r.addSpacing(6)
        self.titulo_pecas = QLabel(tr("pecas_titulo"))
        f2 = self.titulo_pecas.font()
        f2.setBold(True)
        self.titulo_pecas.setFont(f2)
        lay_r.addWidget(self.titulo_pecas)
        self.pecas = QLabel("—")
        self.pecas.setWordWrap(True)
        lay_r.addWidget(self.pecas)
        self.pecas_detalhe = QLabel("")
        self.pecas_detalhe.setWordWrap(True)
        self.pecas_detalhe.setStyleSheet(
            "QLabel { color:#5a6672; font-size:11px; }")
        lay_r.addWidget(self.pecas_detalhe)

        # a lista de juntas ficou (é útil para conferir), mas DENTRO da
        # seção do resumo, sem botão nem seção própria
        self.juntas = QLabel("—")
        self.juntas.setWordWrap(True)
        self.juntas.setStyleSheet(
            "QLabel { color:#5a6672; font-size:11px; }")
        lay_r.addWidget(QLabel(tr("juntas_titulo")))
        lay_r.addWidget(self.juntas)
        lay.addWidget(secao_r)

        lay.addStretch(1)
        self.refresh()

    def _reconstruir(self, novo_idioma: str | None = None) -> None:
        """Recria o painel no idioma pedido (ou no do IngeTrazo).

        Os TEXTOS aparecem na construção do painel, então trocar só uma
        variável não muda nada na tela — é preciso montar de novo. O estado
        (sistema, DN, tipo de registro, bitola...) é guardado antes e
        devolvido depois, para a troca de idioma não mexer no que o usuário
        estava fazendo.
        """
        alvo = novo_idioma or _ler_idioma_do_host(self.app)
        definir_idioma(alvo)
        # guarda o estado dos controles
        def _dado(cmb):
            try:
                return cmb.currentData() if cmb is not None else None
            except Exception:  # noqa: BLE001
                return None
        estado = {k: _dado(getattr(self, k, None)) for k in (
            "cmb", "dn", "cmb_reg", "cmb_lado", "cmb_acab", "cmb_fix",
            "cmb_bif", "cmb_transp", "cmb_transp_lado",
            "cmb_caixa_tipo", "cmb_caixa_bitola")}
        # apaga o conteúdo antigo
        try:
            while self._outer.count():
                item = self._outer.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.setParent(None)
                    w.deleteLater()
        except Exception:  # noqa: BLE001
            pass
        self._montar()
        # devolve o estado
        for nome, valor in estado.items():
            cmb = getattr(self, nome, None)
            if cmb is None or valor is None:
                continue
            try:
                i = cmb.findData(valor)
                if i >= 0:
                    cmb.setCurrentIndex(i)
            except Exception:  # noqa: BLE001
                pass
        # as bitolas da caixa dependem do tipo: recarrega depois de tudo
        try:
            self._trocar_tipo_caixa()
            if estado.get("cmb_caixa_bitola") is not None:
                i = self.cmb_caixa_bitola.findData(estado["cmb_caixa_bitola"])
                if i >= 0:
                    self.cmb_caixa_bitola.setCurrentIndex(i)
        except Exception:  # noqa: BLE001
            pass
        self.refresh()

    # ---- opções -------------------------------------------------------------
    def _secao(self, titulo: str, chave: str):
        """Uma parte do painel que FECHA no clique do título.

        Usa o ``FoldSection`` do IngeTrazo (que lembra o estado nas
        preferências); se a versão não o tiver, cai num ``QGroupBox``
        checável — o comportamento essencial é o mesmo.
        """
        try:
            from views.fold_section import FoldSection
            fs = FoldSection(titulo, chave)
            lay = QVBoxLayout(fs.body)
            lay.setContentsMargins(6, 4, 6, 4)
            fs.body.setLayout(lay)
            return fs, lay
        except Exception:  # noqa: BLE001 — host sem FoldSection
            from PySide6.QtWidgets import QGroupBox
            gb = QGroupBox(titulo)
            gb.setCheckable(True)
            gb.setChecked(True)
            lay = QVBoxLayout(gb)
            lay.setContentsMargins(6, 4, 6, 4)
            return gb, lay

    def _trocar_registro(self) -> None:
        _Estado.registro_tipo = self.cmb_reg.currentData() or "esfera"

    def _trocar_lado(self) -> None:
        _Estado.registro_lado = int(self.cmb_lado.currentData() or 0)

    def _trocar_acab(self) -> None:
        _Estado.registro_acabamento = bool(self.cmb_acab.currentData())

    def _trocar_fix(self) -> None:
        _Estado.registro_fixacao = self.cmb_fix.currentData() or "soldavel"

    def _inserir_registro(self) -> None:
        """Ativa a ferramenta: o próximo clique no eixo insere o registro."""
        try:
            self.app.viewport.set_active_tool(InserirRegistroTool())
        except Exception as exc:  # noqa: BLE001
            self.mostrar_dica(tr("m_erro_ferramenta", erro=exc))

    def _trocar_tipo_caixa(self) -> None:
        """Recarrega a lista de BITOLAS do tipo de caixa escolhido.

        Cada tipo tem a sua tabela (a sifonada trabalha com 100/150/250, a
        de gordura com 388x415x567, a de inspeção com 388x458x249). Sem
        isto, escolher gordura mantinha a lista da sifonada e a inserção
        falhava em silêncio — a bitola escolhida não existia no tipo.
        """
        tipo = self.cmb_caixa_tipo.currentData()
        self.cmb_caixa_bitola.blockSignals(True)
        self.cmb_caixa_bitola.clear()
        tabela = (CAIXAS.get(tipo) or {}).get("bitolas") or {}
        for bit, c in tabela.items():
            corpo = _diametro_do_corpo(c)
            self.cmb_caixa_bitola.addItem(
                f"{bit} mm (corpo Ø{corpo:.0f})", bit)
        self.cmb_caixa_bitola.blockSignals(False)

    def _inserir_caixa(self) -> None:
        """Ativa a ferramenta: o próximo clique no local insere a caixa."""
        try:
            self.app.viewport.set_active_tool(InserirCaixaTool())
            self.mostrar_dica(
                tr("m_caixa_clique"))
        except Exception as exc:  # noqa: BLE001
            self.mostrar_dica(tr("m_erro_ferramenta", erro=exc))

    def _inserir_transposicao(self) -> None:
        """Ativa a ferramenta da curva de transposição."""
        try:
            self.app.viewport.set_active_tool(InserirTransposicaoTool())
        except Exception as exc:  # noqa: BLE001
            self.mostrar_dica(tr("m_erro_ferramenta", erro=exc))

    def _trocar_sistema(self) -> None:
        sis = self.cmb.currentData()
        _Estado.sistema = sis
        self.dn.blockSignals(True)
        self.dn.clear()
        for d in DNS:
            if d in ESPESSURA_PAREDE_MM.get(sis, {}):
                self.dn.addItem(f"DN {d}", d)
        self.dn.blockSignals(False)
        idx = self.dn.findData(_Estado.dn)
        self.dn.setCurrentIndex(idx if idx >= 0 else 0)
        self._trocar_dn()

    def _trocar_dn(self) -> None:
        d = self.dn.currentData()
        if d is not None:
            _Estado.dn = int(d)

    def _aplicar_sistema_dn(self) -> None:
        """Aplica sistema e DN atuais ao(s) ramal(ns) selecionado(s)."""
        try:
            selecao = list(getattr(self.app.scene, "selection", None) or ())
        except Exception:  # noqa: BLE001
            selecao = []
        alvos = []
        for g in selecao:
            ext = getattr(g, "ext", None)
            if isinstance(ext, dict) and isinstance(ext.get(KEY), dict):
                d = ext[KEY]
                if "peca" not in d and "registro" not in d and "luva" not in d:
                    alvos.append((g, d))
        if not alvos:
            if selecao:
                nomes = [getattr(g, "name", str(g)) for g in selecao[:3]]
                self.mostrar_dica(
                    tr("m_sel_nao_ramal", nomes=", ".join(nomes)))
            else:
                self.mostrar_dica(
                    tr("m_selecione_ramal"))
            return
        sis = self.cmb.currentData()
        dn = self.dn.currentData()
        if sis is None or dn is None:
            self.mostrar_dica(tr("m_escolha_sis_dn"))
            return
        sis = str(sis)
        dn = int(dn)
        from core.history import SnapshotImport

        feitos: list = []

        def mutate(sc):
            _regerar_completo(sc, [g for g, _d in alvos], sis, dn)

        try:
            self.app.viewport.history.execute(SnapshotImport(mutate))
            notify = getattr(self.app.viewport, "notify_scene_changed", None)
            if callable(notify):
                notify()
            self.app.viewport.update()
        except Exception as exc:  # noqa: BLE001
            self.mostrar_dica(tr("m_erro_aplicar", erro=exc))
            return
        self.mostrar_dica(
            tr("m_aplicado", sis=nome_sistema(sis), dn=dn, n=len(alvos)))
        self.refresh()

    def mostrar_dica(self, texto: str) -> None:
        self.dica.setText(texto)

    def _desenhar_sobre_linha(self) -> None:
        """Botão 1: o eixo segue uma linha já desenhada, respeitando o snap."""
        self._ativar_traco(seguir=True)

    def _ativar_traco(self, seguir: bool) -> None:
        vp = self.app.viewport
        try:
            tool = TraçarEixoTool()
            tool.seguir_linha = seguir
            vp.set_active_tool(tool)
            if seguir:
                self.mostrar_dica(
                    tr("m_mire_linha"))
            else:
                self.mostrar_dica(
                    tr("m_clique_pontos"))
        except Exception as exc:  # noqa: BLE001 — o host decide
            self.mostrar_dica(tr("m_erro_ferramenta", erro=exc))

    def criar_tubo(self, nos, sis, dn) -> None:
        criar_tubo(self.app.viewport, nos, sis, dn)
        self.refresh()

    def _trocar_bifurcacao(self) -> None:
        """Grava a peça de bifurcação no ramal SELECIONADO.

        Qual ramal? O que estiver selecionado no documento (a seleção do
        IngeTrazo) e pertencer a esta extensão. Sem seleção, aplica ao
        último ramal criado — que é o caso comum: acabou de tubular e quer
        dizer que ali é tê, não Y.
        """
        escolha = self.cmb_bif.currentData() or "Y"
        alvo = None
        try:
            selecao = list(getattr(self.app.scene, "selection", None) or ())
        except Exception:  # noqa: BLE001
            selecao = []
        for g in selecao:
            ext = getattr(g, "ext", None)
            if isinstance(ext, dict) and isinstance(ext.get(KEY), dict):
                alvo = g
                break
        if alvo is None:
            tubos = self._tubos()
            if tubos:
                alvo = tubos[-1][0]
        if alvo is None:
            self.mostrar_dica(tr("m_sel_para_bif"))
            return
        try:
            d = dict(alvo.ext[KEY])
            d["peca_bifurcacao"] = escolha
            alvo.ext = dict(alvo.ext)
            alvo.ext[KEY] = d
        except Exception as exc:  # noqa: BLE001
            self.mostrar_dica(tr("m_erro_gravar", erro=exc))
            return
        self.mostrar_dica(
            tr("m_bif_gravada", nome=alvo.name, peca=(tr("bif_te") if escolha == "TE" else tr("bif_y"))))
        self.refresh()

    def _tubular_linhas(self) -> None:
        """Cria tubos sobre as linhas que o usuário selecionou."""
        try:
            feitos = tubular_sobre_linhas(self.app.viewport,
                                          _Estado.sistema, _Estado.dn)
        except Exception as exc:  # noqa: BLE001 — o host decide
            self.mostrar_dica(tr("m_erro_tubular", erro=exc))
            return
        if feitos:
            self.mostrar_dica(
                tr("m_linhas_tubuladas", n=len(feitos)))
        else:
            self.mostrar_dica(tr("m_linhas_instrucao"))
        self.refresh()

    # ---- leitura do documento ----------------------------------------------
    def _tubos(self):
        """Os grupos desta extensão no documento, com seus dados."""
        saida = []
        for g in self.app.scene.groups:
            ext = getattr(g, "ext", None)
            if isinstance(ext, dict) and KEY in ext:
                d = ext[KEY]
                if isinstance(d, dict):
                    saida.append((g, d))
        return saida

    def refresh(self) -> None:
        try:
            tubos = self._tubos()
        except Exception as exc:  # noqa: BLE001
            self.lista.setText(f"(erro: {exc})")
            return
        if not tubos:
            self.lista.setText("Nenhum ramal ainda. Use o botão 1 ou o 2.")
            self.resumo.setText("")
            self._mostrar_pecas(None)
            self.juntas.setText("—")
            return
        por_dn: dict = {}
        total = 0.0
        linhas = []
        for g, d in tubos:
            c = float(d.get("comprimento", 0.0) or 0.0)
            total += c
            chave = (d.get("sistema", "?"), int(d.get("dn", 0) or 0))
            por_dn[chave] = por_dn.get(chave, 0.0) + c
            linhas.append(f"• {g.name}")
        self.lista.setText("\n".join(linhas))
        res = [f"Total de eixo: {total:.2f} m", ""]
        for (sis, dn), c in sorted(por_dn.items()):
            res.append(f"{sis} DN{dn}: {c:.2f} m")
        self.resumo.setText("\n".join(res))
        # Peças derivadas dos eixos gravados (não da malha).
        try:
            self._mostrar_pecas(pecas_do_documento(self.app.scene))
        except Exception as exc:  # noqa: BLE001
            self.pecas.setText(f"(erro ao derivar: {exc})")
        # Juntas: a proposta por nó, com o DN dos dois lados.
        try:
            self._mostrar_juntas(propor_juntas(self.app.scene))
        except Exception as exc:  # noqa: BLE001
            self.juntas.setText(f"(erro ao propor: {exc})")

    def _alternativas(self) -> None:
        """Mostra as peças alternativas para a peça selecionada."""
        from PySide6.QtWidgets import QDialog, QInputDialog

        candidatas = pecas_da_selecao(self.app.viewport)
        if not candidatas:
            self.mostrar_dica(
                tr("m_selec_peca"))
            return
        grupo = candidatas[0]
        if len(candidatas) > 1:
            # o ramal tem várias peças: deixa escolher qual trocar
            rotulos = []
            for c in candidatas:
                p = c.ext[KEY]["peca"]
                no = p.get("no") or (0, 0, 0)
                rotulos.append(
                    f"{nome_peca(p.get('tipo'))} "
                    f"DN{p.get('dn')} ({no[0]:.2f}, {no[1]:.2f}, {no[2]:.2f})")
            escolha, ok = QInputDialog.getItem(
                self.app.window, "Qual peça?", "Peça deste ramal:",
                rotulos, 0, False)
            if not ok:
                return
            grupo = candidatas[rotulos.index(escolha)]
        d = grupo.ext[KEY]["peca"]
        alts = alternativas_da_peca(d.get("tipo"), d.get("dn"),
                                     d.get("dn_j"), d.get("sistema"),
                                     fixacao=d.get("fixacao"))
        if not alts:
            self.mostrar_dica(
                tr("m_sem_alternativa", nome=nome_peca(d.get("tipo")), dn=d.get("dn")))
            return
        dlg = QDialog(self.app.window)
        dlg.setWindowTitle("Alternativas da peça")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(
            f"{nome_peca(d.get('tipo'))} DN{d.get('dn')}"
            f" · {', '.join(d.get('ramais') or [])}"))
        for a in alts:
            b = QPushButton(
                f"{nome_peca(a['tipo'])} · {a['codigo']}"
                + (f" ({FIXACOES.get(a.get('fixacao'), a.get('fixacao'))})"
                   if a.get("fixacao") else ""))
            b.clicked.connect(
                lambda _=False, a=a: (trocar_peca(self.app.viewport, grupo,
                                                  a["tipo"], a), dlg.accept()))
            lay.addWidget(b)
        dlg.exec()

    def _regenerar(self) -> None:
        """Refaz as peças materializadas (uma etapa de desfazer)."""
        try:
            feitos = regenerar_pecas(self.app.viewport)
        except Exception as exc:  # noqa: BLE001
            self.mostrar_dica(tr("m_erro_regenerar", erro=exc))
            return
        self.refresh()

    def _materializar(self) -> None:
        """Cria as peças da proposta. Com seleção, só nos ramais escolhidos.

        A seleção pode ser o GRUPO do ramal (nome longo, «Água fria · Ramal 7 —
        DN40») ou a peça: o nome curto («Ramal 7») fica em
        ``ext.hidraulica.ramal``. Comparar só o nome do objeto não achava nada —
        por isto o botão parecia não funcionar com ramais selecionados.
        """
        try:
            juntas = propor_juntas(self.app.scene)
        except Exception as exc:  # noqa: BLE001
            self.mostrar_dica(tr("m_erro_propor", erro=exc))
            return
        if not juntas:
            self.mostrar_dica(
                tr("m_sem_juntas_novas"))
            return
        # Nomes curtos dos ramais selecionados (grupo, peça ou qualquer objeto
        # com ext.hidraulica.ramal).
        sel = ramais_selecionados(self.app.scene)
        if sel:
            filtradas = [j for j in juntas
                         if any(r in sel or any(r in n for n in sel)
                                for r in (j.get("ramais") or []))]
            if not filtradas:
                self.mostrar_dica(
                    tr("m_sel_sem_juntas", n=len(juntas)))
                return
            juntas = filtradas
        feitos = materializar_juntas(self.app.viewport, juntas)
        faltando = [j for j in juntas if not j.get("catalogo")]
        if faltando:
            dns = sorted({j.get("dn") for j in faltando})
            tipos = sorted({nome_peca(j["tipo"])
                            for j in faltando})
            self.mostrar_dica(
                f"{len(feitos)} peça(s) criada(s). {len(faltando)} junta(s) "
                f"sem peça no catálogo: {', '.join(tipos)} DN"
                f"{'/'.join(str(d) for d in dns)}. Acrescente a peça em "
                f"CATALOGO (tipo, bitola, sistema) e use «Regenerar peças».")
        elif feitos:
            self.mostrar_dica(tr("m_pecas_criadas", n=len(feitos)))
        self.refresh()

    def _mostrar_juntas(self, juntas) -> None:
        """Lista a proposta de juntas — uma linha por nó, com o default."""
        if not juntas:
            self.juntas.setText("Nenhuma junta: os ramais estão retos.")
            return
        linhas = []
        for j in juntas:
            nome = nome_peca(j["tipo"])
            if j.get("dn_jusante") and j["dn_jusante"] != j.get("dn"):
                bitola = f"DN{j['dn']}→DN{j['dn_jusante']}"
            else:
                bitola = f"DN{j.get('dn')}"
            linhas.append(f"• {j['id']} {nome} {bitola} — "
                          f"{', '.join(j.get('ramais') or [])}")
        self.juntas.setText("\n".join(linhas))

    def _mostrar_pecas(self, r) -> None:
        """Preenche o bloco de peças a partir do resultado de ``derivar_pecas``."""
        if not r:
            self.pecas.setText("— nenhum ramal para derivar")
            self.pecas_detalhe.setText("")
            return
        pecas = r.get("pecas") or {}
        if not pecas:
            self.pecas.setText("Nenhuma peça: os ramais estão retos ou "
                               "ainda não têm ângulo.")
        else:
            ordem = ["joelho90", "curva45", "curva135",
                     "y", "te", "te_reducao", "reducao"]
            linhas = []
            for cod in ordem:
                q = pecas.get(cod)
                if q:
                    linhas.append(f"• {nome_peca(cod)}: {q} un")
            self.pecas.setText("\n".join(linhas) if linhas else
                               str(pecas))
        # Detalhe: por ramal, e os encontros que geraram tê.
        det = []
        pr = r.get("por_ramal") or {}
        for ramal in sorted(pr):
            partes = [f"{nome_peca(c)} {q}"
                      for c, q in sorted(pr[ramal].items())]
            det.append(f"{ramal}: " + ", ".join(partes))
        enc = r.get("encontros") or []
        if enc:
            det.append("")
            det.append(f"{len(enc)} encontro(s) entre ramais -> tê.")
        self.pecas_detalhe.setText("\n".join(det))


# ---------------------------------------------------------------------------
# Entrada da extensão
# ---------------------------------------------------------------------------

def _dist_ao_trecho(p, a, b) -> float:
    """Distância do ponto ``p`` ao trecho ``a→b``."""
    import math

    v = [b[i] - a[i] for i in range(3)]
    L2 = sum(x * x for x in v)
    if L2 < 1e-12:
        return math.dist(tuple(p), tuple(a))
    w = [p[i] - a[i] for i in range(3)]
    s = max(0.0, min(1.0, sum(w[i] * v[i] for i in range(3)) / L2))
    proj = [a[i] + v[i] * s for i in range(3)]
    return math.dist(tuple(p), proj)


def _ramal_do_ponto(scene, ponto, tol: float = 0.15):
    """O grupo do ramal mais próximo do ponto (até ``tol`` metros)."""
    melhor = None
    melhor_d = tol
    try:
        grupos = list(scene.groups)
    except Exception:  # noqa: BLE001
        return None
    for g in grupos:
        e = getattr(g, "ext", None)
        if not (isinstance(e, dict) and isinstance(e.get(KEY), dict)):
            continue
        d = e[KEY]
        if "peca" in d or "registro" in d:
            continue
        for t in trechos_do_ramal(d):
            dist = _dist_ao_trecho(ponto, t["a"], t["b"])
            if dist < melhor_d:
                melhor_d = dist
                melhor = g
    return melhor


def _trecho_do_ponto(scene, ponto, tol: float = 0.15):
    """``(grupo, trecho, projeção)`` do trecho mais próximo do ponto."""
    import math

    melhor = None
    melhor_d = tol
    try:
        grupos = list(scene.groups)
    except Exception:  # noqa: BLE001
        return None
    for g in grupos:
        e = getattr(g, "ext", None)
        if not (isinstance(e, dict) and isinstance(e.get(KEY), dict)):
            continue
        d = e[KEY]
        if "peca" in d or "registro" in d or "luva" in d:
            continue
        for t in trechos_do_ramal(d):
            a, b = t["a"], t["b"]
            v = [b[i] - a[i] for i in range(3)]
            L2 = sum(x * x for x in v)
            if L2 < 1e-12:
                continue
            w = [ponto[i] - a[i] for i in range(3)]
            s = max(0.0, min(1.0, sum(w[i] * v[i] for i in range(3)) / L2))
            proj = tuple(a[i] + v[i] * s for i in range(3))
            dist = math.dist(tuple(ponto), proj)
            if dist < melhor_d:
                melhor_d = dist
                melhor = (g, t, proj)
    return melhor


class InserirRegistroTool(Tool):
    """Clique no eixo de um ramal para inserir um registro (válvula)."""

    name = "Inserir registro"
    description = tr("m_registro_lado")
    uses_snap = True

    def on_activate(self, viewport):
        viewport.flash_status(tr("m_registro_lado"), 3000)

    def on_deactivate(self, viewport):
        _Estado.registro_hover = None

    def on_hover(self, ctx: ToolContext) -> None:
        p = ctx.world
        _Estado.registro_hover = (p.x(), p.y(), p.z())

    def preview_faces(self):
        """Prévia sólida da manopla no ponto do cursor."""
        p = getattr(_Estado, "registro_hover", None)
        painel = _painel_atual()
        if p is None or painel is None:
            return []
        achado = _trecho_do_ponto(painel.app.scene, p)
        if achado is None:
            return []
        _g, t, proj = achado
        direcao = _un(QVector3D(*t["b"]) - QVector3D(*t["a"]))
        return gerar_registro(
            _Estado.registro_tipo, proj, direcao, int(t.get("dn") or 25),
            _Estado.registro_lado, acabamento=_Estado.registro_acabamento,
            fixacao=_Estado.registro_fixacao).faces

    def on_click(self, ctx: ToolContext) -> None:
        vp = ctx.viewport
        p = ctx.world
        ponto = (p.x(), p.y(), p.z())
        g = _ramal_do_ponto(vp.scene, ponto)
        if g is None:
            _flash(vp, tr("m_clique_eixo"))
            return
        inserir_registro(vp, g, ponto, _Estado.registro_tipo,
                         lado=_Estado.registro_lado,
                         acabamento=_Estado.registro_acabamento,
                         fixacao=_Estado.registro_fixacao)
        painel = _painel_atual()
        if painel is not None:
            painel.refresh()


class InserirCaixaTool(Tool):
    """Clique no ponto da caixa (ou num CÍRCULO desenhado) para inserir."""

    name = "Inserir caixa"
    description = "Clique no ponto da caixa, ou sobre um círculo desenhado."
    uses_snap = True

    def on_activate(self, viewport):
        viewport.flash_status(
            "Clique no ponto da caixa. Se houver um CÍRCULO ali, a bitola "
            "sai do diâmetro dele.", 4000)

    def on_deactivate(self, viewport):
        _Estado.caixa_hover = None

    def on_hover(self, ctx: ToolContext) -> None:
        p = ctx.world
        _Estado.caixa_hover = (p.x(), p.y(), p.z())

    def on_click(self, ctx: ToolContext) -> None:
        import math

        vp = ctx.viewport
        p = ctx.world
        ponto = (p.x(), p.y(), p.z())
        painel = _painel_atual()
        tipo = "sifonada"
        bitola = None
        if painel is not None:
            tipo = painel.cmb_caixa_tipo.currentData() or "sifonada"
            bitola = painel.cmb_caixa_bitola.currentData()
        # Se o clique caiu DENTRO de um círculo desenhado, a bitola sai do
        # diâmetro dele — é o «indicativo» que o projetista deixou em planta.
        for circ in circulos_do_documento(vp.scene):
            cx, cy, cz = circ["centro"]
            # distância horizontal ao centro (a caixa é vista em planta)
            d = math.hypot(ponto[0] - cx, ponto[1] - cy)
            if d <= circ["raio"] * 1.15:
                b = _bitola_do_circulo(circ["raio"] * 2.0, tipo)
                if b:
                    bitola = b
                    ponto = (cx, cy, ponto[2] if abs(cz) < 1e-9 else cz)
                break
        if not bitola:
            # A mensagem diz QUAL tipo e QUAIS bitolas existem: antes a
            # inserção simplesmente não acontecia (a bitola do tipo anterior
            # ficava selecionada, não existia no novo tipo, e nada avisava).
            tabela = (CAIXAS.get(tipo) or {}).get("bitolas") or {}
            opcoes = ", ".join(tabela) if tabela else "—"
            _flash(vp, tr("m_caixa_sem_bitola", tipo=nome_caixa(tipo),
                          opcoes=opcoes))
            return
        # O PONTO VEM DO EIXO, NÃO DO CURSOR. O projetista desenha os eixos
        # abaixo do piso; a caixa tem de sentar exatamente na cota em que a
        # tubulação chega. Usa o eixo do ramal mais perto do clique (até
        # 40 cm); o clique só escolhe ONDE ao longo dele.
        achado = _ponto_no_eixo(vp.scene, ponto, tol=0.40)
        acomodado = False
        if achado is not None:
            q, _t, _g = achado
            # a caixa senta na cota do eixo, na vertical do clique
            ponto = (ponto[0], ponto[1], q[2])
            acomodado = True
        g = inserir_caixa(vp, tipo, bitola, ponto)
        if g is None:
            _flash(vp, tr("m_caixa_falhou", tipo=tipo, bitola=bitola))
            return
        if g is not None:
            _flash(vp, tr("m_caixa_ok", nome=g.name))
            if painel is not None:
                painel.refresh()


class InserirTransposicaoTool(Tool):
    """Clique no eixo de um ramal para inserir uma CURVA DE TRANSPOSIÇÃO."""

    name = "Inserir curva de transposição"
    description = tr("m_transp_clique")
    uses_snap = True

    def on_activate(self, viewport):
        viewport.flash_status(
            tr("m_transp_clique"), 3000)

    def on_deactivate(self, viewport):
        _Estado.transp_hover = None

    def on_hover(self, ctx: ToolContext) -> None:
        p = ctx.world
        _Estado.transp_hover = (p.x(), p.y(), p.z())

    def _lado(self):
        painel = _painel_atual()
        if painel is None:
            return 0
        return int(painel.cmb_transp_lado.currentData() or 0)

    def preview_faces(self):
        p = getattr(_Estado, "transp_hover", None)
        painel = _painel_atual()
        if p is None or painel is None:
            return []
        achado = _trecho_do_ponto(painel.app.scene, p)
        if achado is None:
            return []
        _g, t, proj = achado
        direcao = _un(QVector3D(*t["b"]) - QVector3D(*t["a"]))
        return gerar_curva_transposicao(
            proj, direcao, int(t.get("dn") or 25), lado=self._lado()).faces

    def on_click(self, ctx: ToolContext) -> None:
        vp = ctx.viewport
        p = ctx.world
        ponto = (p.x(), p.y(), p.z())
        g = _ramal_do_ponto(vp.scene, ponto)
        if g is None:
            _flash(vp, tr("m_clique_eixo"))
            return
        dn = None
        painel = _painel_atual()
        if painel is not None:
            dn = painel.cmb_transp.currentData()
        novo = inserir_transposicao(vp, g, ponto, dn=dn, lado=self._lado())
        if novo is None:
            _flash(vp, tr("m_transp_curto"))
            return
        _flash(vp, tr("m_transp_ok", nome=novo.name))
        if painel is not None:
            painel.refresh()


def _normalizar_catalogo() -> None:
    """Ajusta o SISTEMA dos itens: esgoto vale também para pluvial.

    Toda peça de esgoto (EG) serve para água pluvial (PL) — a tubulação e as
    conexões são as mesmas. E esgoto também usa DN 40/50/60.
    """
    for p in CATALOGO:
        s = list(p.get("sistema") or [])
        if "EG" in s and "PL" not in s:
            s.append("PL")
        if 40 <= (p.get("dn") or [0])[0] <= 60 and "EG" not in s:
            s.append("EG")
        p["sistema"] = s


def setup(app) -> None:
    # O português é a BASE: as tabelas `pt` são os próprios dicionários,
    # então nada muda para quem já usa a extensão.
    NOMES_PECA["pt"] = dict(PECAS_NOMES)
    NOMES_REGISTRO["pt"] = dict(REGISTROS_NOMES)
    NOMES_LUVA["pt"] = dict(LUVA_NOMES)
    NOMES_CAIXA["pt"] = {k: v.get("nome", k) for k, v in CAIXAS.items()}
    # idioma do IngeTrazo, se ele expuser um; senão fica em português
    definir_idioma(_ler_idioma_do_host(app))
    _normalizar_catalogo()
    panel = HidraulicaPanel(app)
    app.add_panel("Hidráulica", panel, icon=None)
    _Estado.painel = panel
    app.on_document_changed(panel.refresh)
    try:
        app.add_menu_action("Hidráulica · Salvar lista de materiais (JSON/CSV)",
                            lambda: _salvar_lista(app),
                            tip="Grava orcamento_hidraulico.json e .csv na "
                                "pasta Documentos.")
    except Exception:  # noqa: BLE001
        pass


def _salvar_lista(app) -> None:
    import os

    try:
        caminho = salvar_schedule(app.viewport, app=app)
    except Exception as exc:  # noqa: BLE001
        painel = _painel_atual()
        if painel is not None:
            painel.mostrar_dica(tr("m_erro_salvar", erro=exc))
        return
    pasta = os.path.dirname(caminho)
    html = os.path.join(pasta, _nome_html())
    existe_html = os.path.isfile(html)
    painel = _painel_atual()
    if painel is not None:
        # O usuário precisa saber O QUE foi gravado. Antes, quando o HTML
        # não era achado, a cópia falhava em silêncio e o pacote saía
        # incompleto sem ninguém perceber.
        if existe_html:
            painel.mostrar_dica(tr("m_lista_completa", pasta=pasta))
        else:
            painel.mostrar_dica(tr("m_lista_sem_html", pasta=pasta))
    _flash(app.viewport, tr("m_lista_salva", caminho=caminho))


def _salvar_pdf(app) -> None:
    """PDF da lista, ao lado do .igz (mesma pasta do JSON)."""
    import os

    try:
        jsonv = salvar_schedule(app.viewport, app=app)
        pasta = os.path.dirname(jsonv)
        caminho = salvar_pdf_lista(app.viewport,
                                   os.path.join(pasta, _nome_pdf()))
    except Exception as exc:  # noqa: BLE001
        painel = _painel_atual()
        if painel is not None:
            painel.mostrar_dica(tr("m_erro_pdf", erro=exc))
        return
    painel = _painel_atual()
    if painel is not None:
        painel.mostrar_dica(tr("m_pdf_salvo", caminho=caminho))
    _flash(app.viewport, tr("m_pdf", caminho=caminho))


def _abrir_painel(app):
    p = getattr(_Estado, "painel", None)
    if p is not None:
        try:
            app.show_panel(p.parentWidget())
        except Exception:  # noqa: BLE001
            pass


#: Um comando no menu que só abre o painel (a ferramenta de desenho já
#: aparece sozinha no menu Extensions, por ser um Tool deste arquivo).
def setup_menu(app) -> None:  # pragma: no cover — não é chamado pelo host
    app.add_menu_action("Hidráulica…", lambda: _abrir_painel(app))

