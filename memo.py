import streamlit as st
import pandas as pd
from supabase import create_client, Client
from io import BytesIO
from datetime import datetime

st.set_page_config(page_title="Cadastro de Servidores - bdmemo", layout="wide")

# --- CONEXÃO COM O SUPABASE ---
@st.cache_resource
def init_supabase() -> Client:
    url = st.secrets["supabase"]["url"]
    key = st.secrets["supabase"]["key"]
    return create_client(url, key)

supabase = init_supabase()

# --- AUTENTICAÇÃO GOOGLE ---
if not st.user.is_logged_in:
    st.title("🔐 Acesso Restrito - Sistema de Servidores")
    st.info("Faça login com sua conta Google para acessar o banco de dados **bdmemo**.")
    if st.button("Entrar com o Google", type="primary"):
        st.login()
    st.stop()

# Dados do usuário logado
email_logado = st.user.email
nome_logado = getattr(st.user, "name", email_logado)

# --- REGISTRO DE LOG DE ACESSO (1x por sessão) ---
if "acesso_registrado" not in st.session_state:
    try:
        supabase.table("logs_acesso").insert({
            "email_usuario": email_logado,
            "nome_usuario": nome_logado,
            "data_hora_acesso": datetime.utcnow().isoformat()
        }).execute()
        st.session_state["acesso_registrado"] = True
    except Exception as e:
        st.warning(f"Não foi possível registrar o log de acesso: {e}")

# --- BARRA LATERAL ---
with st.sidebar:
    st.success(f"👤 **{nome_logado}**\n\n{email_logado}")
    if st.button("Sair (Logout)"):
        st.logout()
    st.divider()
    menu = st.radio(
        "Navegação",
        ["📋 Consultar & Relatórios", "➕ Inserir Servidor", "✏️ Editar / Alterar", "🗑️ Excluir", "🕒 Logs de Acesso"]
    )

# --- FUNÇÃO PARA CARREGAR DADOS ---
def carregar_servidores():
    res = supabase.table("cadastro_servidor").select("*").order("id").execute()
    return pd.DataFrame(res.data) if res.data else pd.DataFrame()

st.title("Sistema de Gestão - Cadastro de Servidores")

# ==========================================
# MÓDULO 1: CONSULTAR & RELATÓRIOS
# ==========================================
if menu == "📋 Consultar & Relatórios":
    st.subheader("Consulta e Exportação de Relatórios")
    df = carregar_servidores()

    if df.empty:
        st.info("Nenhum servidor cadastrado na tabela `cadastro_servidor`.")
    else:
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            busca = st.text_input("Buscar por Nome ou Matrícula:")
        with col_f2:
            status_opcoes = ["Todos"] + sorted(df["status"].dropna().unique().tolist()) if "status" in df.columns else ["Todos"]
            filtro_status = st.selectbox("Filtrar por Status:", status_opcoes)

        df_filtrado = df.copy()
        if busca:
            df_filtrado = df_filtrado[
                df_filtrado["nome"].str.contains(busca, case=False, na=False) |
                df_filtrado["matricula"].astype(str).str.contains(busca, case=False, na=False)
            ]
        if filtro_status != "Todos":
            df_filtrado = df_filtrado[df_filtrado["status"] == filtro_status]

        st.metric("Total de Registros Exibidos", len(df_filtrado))
        st.dataframe(df_filtrado, use_container_width=True, hide_index=True)

        # Exportação de Relatórios
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            csv = df_filtrado.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 Baixar Relatório (CSV)",
                data=csv,
                file_name="relatorio_servidores.csv",
                mime="text/csv"
            )
        with col_d2:
            buffer = BytesIO()
            with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                df_filtrado.to_excel(writer, index=False, sheet_name="Servidores")
            st.download_button(
                label="📊 Baixar Relatório (Excel)",
                data=buffer.getvalue(),
                file_name="relatorio_servidores.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

# ==========================================
# MÓDULO 2: INSERÇÃO
# ==========================================
elif menu == "➕ Inserir Servidor":
    st.subheader("Cadastrar Novo Servidor")
    with st.form("form_inserir", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            matricula = st.text_input("Matrícula *")
            nome = st.text_input("Nome Completo *")
            cargo = st.text_input("Cargo")
        with col2:
            setor = st.text_input("Setor / Lotação")
            email = st.text_input("E-mail Institucional")
            status = st.selectbox("Status", ["Ativo", "Inativo", "Férias", "Licença"])

        submitted = st.form_submit_button("Salvar Cadastro", type="primary")
        if submitted:
            if not matricula or not nome:
                st.error("Os campos **Matrícula** e **Nome Completo** são obrigatórios.")
            else:
                try:
                    supabase.table("cadastro_servidor").insert({
                        "matricula": matricula.strip(),
                        "nome": nome.strip(),
                        "cargo": cargo.strip(),
                        "setor": setor.strip(),
                        "email": email.strip(),
                        "status": status
                    }).execute()
                    st.success(f"Servidor **{nome}** cadastrado com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao inserir registro: {e}")

# ==========================================
# MÓDULO 3: EDIÇÃO / ALTERAÇÃO
# ==========================================
elif menu == "✏️ Editar / Alterar":
    st.subheader("Editar Cadastro Existente")
    df = carregar_servidores()

    if df.empty:
        st.info("Nenhum registro disponível para edição.")
    else:
        opcoes = {f"{row['matricula']} - {row['nome']}": row for _, row in df.iterrows()}
        selecionado = st.selectbox("Selecione o servidor para editar:", list(opcoes.keys()))
        dados_atuais = opcoes[selecionado]

        with st.form("form_editar"):
            col1, col2 = st.columns(2)
            with col1:
                nova_matricula = st.text_input("Matrícula *", value=str(dados_atuais.get("matricula", "")))
                novo_nome = st.text_input("Nome Completo *", value=str(dados_atuais.get("nome", "")))
                novo_cargo = st.text_input("Cargo", value=str(dados_atuais.get("cargo", "") or ""))
            with col2:
                novo_setor = st.text_input("Setor / Lotação", value=str(dados_atuais.get("setor", "") or ""))
                novo_email = st.text_input("E-mail Institucional", value=str(dados_atuais.get("email", "") or ""))
                lista_status = ["Ativo", "Inativo", "Férias", "Licença"]
                idx_status = lista_status.index(dados_atuais["status"]) if dados_atuais.get("status") in lista_status else 0
                novo_status = st.selectbox("Status", lista_status, index=idx_status)

            atualizar = st.form_submit_button("Salvar Alterações", type="primary")
            if atualizar:
                try:
                    supabase.table("cadastro_servidor").update({
                        "matricula": nova_matricula.strip(),
                        "nome": novo_nome.strip(),
                        "cargo": novo_cargo.strip(),
                        "setor": novo_setor.strip(),
                        "email": novo_email.strip(),
                        "status": novo_status
                    }).eq("id", int(dados_atuais["id"])).execute()
                    st.success("Cadastro atualizado com sucesso!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao atualizar: {e}")

# ==========================================
# MÓDULO 4: EXCLUSÃO
# ==========================================
elif menu == "🗑️ Excluir":
    st.subheader("Excluir Registro")
    df = carregar_servidores()
    if df.empty:
        st.info("Nenhum registro disponível.")
    else:
        opcoes = {f"{row['matricula']} - {row['nome']}": int(row["id"]) for _, row in df.iterrows()}
        alvo = st.selectbox("Selecione o servidor para remover:", list(opcoes.keys()))
        st.warning(f"Atenção: você está prestes a excluir **{alvo}** permanentemente.")
        if st.button("Confirmar Exclusão", type="primary"):
            try:
                supabase.table("cadastro_servidor").delete().eq("id", opcoes[alvo]).execute()
                st.success("Registro excluído com sucesso!")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao excluir: {e}")

# ==========================================
# MÓDULO 5: LOGS DE ACESSO
# ==========================================
elif menu == "🕒 Logs de Acesso":
    st.subheader("Histórico de Usuários que Acessaram o Sistema")
    res_logs = supabase.table("logs_acesso").select("*").order("data_hora_acesso", desc=True).limit(200).execute()
    df_logs = pd.DataFrame(res_logs.data) if res_logs.data else pd.DataFrame()
    if df_logs.empty:
        st.info("Nenhum acesso registrado ainda.")
    else:
        st.dataframe(df_logs, use_container_width=True, hide_index=True)                              
