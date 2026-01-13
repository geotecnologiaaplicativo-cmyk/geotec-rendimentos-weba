import streamlit as st
from supabase import create_client, Client
import pandas as pd
from datetime import datetime, date, timedelta
import time

# ========================================
# CONFIGURAÇÃO SUPABASE
# ========================================
SUPABASE_URL = "https://bjsaxhmdwgealbnmljrd.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImJqc2F4aG1kd2dlYWxibm1sanJkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjY0OTQxOTgsImV4cCI6MjA4MjA3MDE5OH0.2Q25JfdwE9ajFQCUEdCqPLxa9RtB53XW_iqujIvEpPs"

@st.cache_resource
def get_supabase_client() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_KEY)

supabase = get_supabase_client()

# ========================================
# CONFIGURAÇÃO DA PÁGINA
# ========================================
st.set_page_config(
    page_title="Geotec Laguna - Rendimentos",
    page_icon="🚜",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# CSS Customizado
st.markdown("""
    <style>
    .main {
        background: linear-gradient(180deg, #0D47A1 0%, #1565C0 100%);
        padding: 0;
    }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    .stButton>button {
        background-color: #00E676 !important;
        color: #0D47A1 !important;
        font-weight: bold;
        border-radius: 8px;
        border: none;
        height: 45px;
        font-size: 16px;
    }
    label {
        color: white !important;
        font-weight: 500;
    }
    .hora-label {
        background: #0D47A1;
        color: white;
        padding: 10px;
        border-radius: 8px;
        font-weight: bold;
        font-size: 16px;
        text-align: center;
        margin-bottom: 8px;
    }
    </style>
""", unsafe_allow_html=True)

# ========================================
# FUNÇÕES DO BANCO DE DADOS
# ========================================

@st.cache_data(ttl=300)
def buscar_equipamentos():
    """Busca equipamentos únicos"""
    try:
        response = supabase.table('rendimentos_operacionais').select('equipamento').execute()
        if response.data:
            equipamentos = sorted(list(set([r['equipamento'] for r in response.data])))
            if equipamentos:
                return equipamentos
    except:
        pass
    return ["36078", "36079", "36080", "36081"]

@st.cache_data(ttl=300)
def buscar_operacoes():
    """Busca operações únicas"""
    try:
        response = supabase.table('rendimentos_operacionais').select('operacao').execute()
        if response.data:
            operacoes = sorted(list(set([r['operacao'] for r in response.data])))
            if operacoes:
                return operacoes
    except:
        pass
    return ["Plantio", "Colheita", "Aplicação", "Preparo"]

def buscar_rendimentos_equipamento(equipamento, data_selecionada, operacao):
    """Busca rendimentos já salvos"""
    try:
        response = supabase.table('rendimentos_operacionais')\
            .select('hora, rendimento')\
            .eq('equipamento', equipamento)\
            .eq('data', str(data_selecionada))\
            .eq('operacao', operacao)\
            .execute()
        
        if response.data:
            return {int(r['hora']): float(r['rendimento']) for r in response.data}
    except:
        pass
    return {}

def salvar_lancamento(equipamento, data_selecionada, operacao, fazenda, operador, rendimentos_por_hora):
    """Salva ou atualiza lançamentos"""
    try:
        registros_salvos = 0
        registros_atualizados = 0
        
        for hora, valor in rendimentos_por_hora.items():
            if valor and float(valor) > 0:
                existing = supabase.table('rendimentos_operacionais')\
                    .select('id')\
                    .eq('equipamento', equipamento)\
                    .eq('data', str(data_selecionada))\
                    .eq('hora', hora)\
                    .eq('operacao', operacao)\
                    .execute()
                
                if existing.data:
                    supabase.table('rendimentos_operacionais')\
                        .update({
                            'rendimento': float(valor),
                            'operador': operador,
                            'fazenda': fazenda if fazenda else '',
                            'lancado_por': operador,
                            'lancado_em': datetime.now().isoformat()
                        })\
                        .eq('id', existing.data[0]['id'])\
                        .execute()
                    registros_atualizados += 1
                else:
                    registro = {
                        'equipamento': equipamento,
                        'data': str(data_selecionada),
                        'hora': int(hora),
                        'operacao': operacao,
                        'fazenda': fazenda if fazenda else '',
                        'operador': operador,
                        'rendimento': float(valor),
                        'lancado_por': operador,
                        'sincronizado': True
                    }
                    supabase.table('rendimentos_operacionais').insert([registro]).execute()
                    registros_salvos += 1
        
        msg = f"✅ {registros_salvos} novos"
        if registros_atualizados > 0:
            msg += f" | {registros_atualizados} atualizados"
        
        return True, msg
    except Exception as e:
        return False, f"❌ Erro: {str(e)}"

def buscar_grid(data_selecionada, operacao):
    """Monta grid de rendimentos"""
    try:
        query = supabase.table('rendimentos_operacionais')\
            .select('equipamento, hora, rendimento')\
            .eq('data', str(data_selecionada))
        
        if operacao and operacao != "Todas":
            query = query.eq('operacao', operacao)
        
        response = query.execute()
        
        if not response.data:
            return None
        
        df = pd.DataFrame(response.data)
        
        # ✅ CORRIGIDO: Converte hora para string para evitar warning
        df['hora'] = df['hora'].astype(str)
        
        pivot = df.pivot_table(
            index='equipamento',
            columns='hora',
            values='rendimento',
            aggfunc='sum',
            fill_value=0
        )
        
        # ✅ CORRIGIDO: Garante que todas as colunas sejam strings
        pivot.columns = pivot.columns.astype(str)
        
        pivot['Total'] = pivot.sum(axis=1)
        pivot.loc['Total'] = pivot.sum(axis=0)
        
        return pivot
    except Exception as e:
        st.error(f"Erro ao montar grid: {e}")
        return None

# ========================================
# INICIALIZAÇÃO DO ESTADO
# ========================================
if 'modo' not in st.session_state:
    st.session_state.modo = 'LANCAMENTO'

if 'rendimentos_hora' not in st.session_state:
    st.session_state.rendimentos_hora = {}

if 'user_email' not in st.session_state:
    st.session_state.user_email = "operador@laguna.com"

if 'equipamento_atual' not in st.session_state:
    st.session_state.equipamento_atual = None

if 'data_atual' not in st.session_state:
    st.session_state.data_atual = date.today()

if 'operacao_atual' not in st.session_state:
    st.session_state.operacao_atual = None

# ========================================
# HEADER COM SELEÇÃO DE MODO
# ========================================
col_header1, col_header2, col_header3 = st.columns([1, 1, 1])

with col_header1:
    if st.button("📝 Lançamento", key="btn_lancamento", type="primary" if st.session_state.modo == "LANCAMENTO" else "secondary"):
        st.session_state.modo = "LANCAMENTO"
        st.rerun()

with col_header2:
    if st.button("📊 Grid", key="btn_grid", type="primary" if st.session_state.modo == "GRID" else "secondary"):
        st.session_state.modo = "GRID"
        st.rerun()

with col_header3:
    if st.button("📈 Dashboard", key="btn_dashboard", type="primary" if st.session_state.modo == "DASHBOARD" else "secondary"):
        st.session_state.modo = "DASHBOARD"
        st.rerun()

st.markdown("---")

# ========================================
# MODO: LANÇAMENTO
# ========================================
if st.session_state.modo == "LANCAMENTO":
    st.markdown("## 📝 Lançamento de Rendimentos")
    
    # Data e botão de recarregar
    col_date, col_reload = st.columns([3, 1])
    
    with col_date:
        data_lancamento = st.date_input(
            "📅 Data",
            value=st.session_state.data_atual,
            max_value=date.today(),
            key="date_lancamento"
        )
    
    with col_reload:
        st.write("")
        if st.button("🔄 Recarregar", key="btn_reload"):
            # ✅ Atualiza timestamp para forçar recriação dos widgets
            st.session_state.form_timestamp = datetime.now().timestamp()
            st.session_state.last_cache_key = ""
            st.session_state.rendimentos_hora = {}
            st.rerun()
    
    st.caption(f"📅 {data_lancamento.strftime('%d/%m/%Y (%A)')}")
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        equipamentos = buscar_equipamentos()
        if st.session_state.equipamento_atual is None and equipamentos:
            st.session_state.equipamento_atual = equipamentos[0]
        
        equipamento = st.selectbox(
            "🚜 Equipamento",
            equipamentos,
            index=equipamentos.index(st.session_state.equipamento_atual) if st.session_state.equipamento_atual in equipamentos else 0,
            key="select_equipamento"
        )
    
    with col2:
        operacoes = buscar_operacoes()
        if st.session_state.operacao_atual is None and operacoes:
            st.session_state.operacao_atual = operacoes[0]
        
        operacao = st.selectbox(
            "⚙️ Operação",
            operacoes,
            index=operacoes.index(st.session_state.operacao_atual) if st.session_state.operacao_atual in operacoes else 0,
            key="select_operacao"
        )
    
    # ✅ Verificar se precisa recarregar dados
    cache_key = f"{equipamento}_{operacao}_{data_lancamento}"
    
    # Inicializa last_cache_key se não existir
    if 'last_cache_key' not in st.session_state:
        st.session_state.last_cache_key = ""
    
    # Inicializa timestamp se não existir
    if 'form_timestamp' not in st.session_state:
        st.session_state.form_timestamp = datetime.now().timestamp()
    
    # Se mudou qualquer coisa, recarrega
    if st.session_state.last_cache_key != cache_key:
        # Atualiza estados
        st.session_state.equipamento_atual = equipamento
        st.session_state.operacao_atual = operacao
        st.session_state.data_atual = data_lancamento
        st.session_state.last_cache_key = cache_key
        
        # ✅ Atualiza timestamp para forçar recriação dos widgets
        st.session_state.form_timestamp = datetime.now().timestamp()
        
        # Busca rendimentos do banco
        with st.spinner("🔍 Buscando lançamentos..."):
            rendimentos_db = buscar_rendimentos_equipamento(equipamento, data_lancamento, operacao)
        
        # ✅ DEBUG: Mostra o que encontrou
        if rendimentos_db:
            st.session_state.rendimentos_hora = rendimentos_db.copy()
            st.success(f"✅ Encontrados {len(rendimentos_db)} horários: {list(rendimentos_db.keys())}")
            
            # Mostra os valores carregados
            with st.expander("🔍 Ver valores carregados"):
                for h, v in sorted(rendimentos_db.items()):
                    st.write(f"Hora {h:02d}:00 = {v}")
        else:
            st.session_state.rendimentos_hora = {}
            st.info("📝 Nenhum lançamento encontrado - novo registro")
        
        time.sleep(0.5)
        st.rerun()
    
    st.markdown("---")
    st.markdown("### ⏰ Rendimentos por Hora")
    
    # Exibe os horários
    horas_trabalho = range(7, 18)
    
    for hora in horas_trabalho:
        col_hora, col_input = st.columns([1, 3])
        
        with col_hora:
            st.markdown(f'<div class="hora-label">{hora:02d}:00</div>', unsafe_allow_html=True)
        
        with col_input:
            # ✅ Pega valor do session_state
            valor_salvo = st.session_state.rendimentos_hora.get(hora, 0.0)
            
            # ✅ Key dinâmica com timestamp para forçar recriação
            valor = st.number_input(
                f"Rendimento hora {hora}",
                min_value=0.0,
                max_value=999.99,
                value=float(valor_salvo),
                step=0.1,
                key=f"hora_{hora}_{st.session_state.form_timestamp}",  # ✅ KEY DINÂMICA
                label_visibility="collapsed",
                format="%.2f"
            )
            
            # Atualiza no session_state
            st.session_state.rendimentos_hora[hora] = valor
    
    st.markdown("---")
    
    col_btn1, col_btn2 = st.columns(2)
    
    with col_btn1:
        if st.button("❌ Cancelar", key="btn_cancelar", type="secondary"):
            st.session_state.rendimentos_hora = {}
            st.session_state.form_timestamp = datetime.now().timestamp()
            st.rerun()
    
    with col_btn2:
        if st.button("✅ Salvar", key="btn_salvar", type="primary"):
            rendimentos_validos = {h: v for h, v in st.session_state.rendimentos_hora.items() if v > 0}
            
            if not rendimentos_validos:
                st.error("⚠️ Preencha pelo menos um horário")
            else:
                with st.spinner("💾 Salvando..."):
                    sucesso, mensagem = salvar_lancamento(
                        equipamento,
                        data_lancamento,
                        operacao,
                        "",
                        st.session_state.user_email,
                        rendimentos_validos
                    )
                    
                    if sucesso:
                        st.success(mensagem)
                        # Limpa cache
                        buscar_equipamentos.clear()
                        buscar_operacoes.clear()
                        time.sleep(1)
                        st.session_state.rendimentos_hora = {}
                        st.session_state.form_timestamp = datetime.now().timestamp()
                        st.session_state.modo = "GRID"
                        st.rerun()
                    else:
                        st.error(mensagem)


# ========================================
# MODO: GRID
# ========================================
elif st.session_state.modo == "GRID":
    st.markdown("## 📊 Grid de Rendimentos")
    
    col1, col2, col3 = st.columns([2, 2, 1])
    
    with col1:
        data_grid = st.date_input(
            "📅 Data",
            value=st.session_state.data_atual,
            max_value=date.today(),
            key="date_grid"
        )
        st.session_state.data_atual = data_grid
    
    with col2:
        operacoes = buscar_operacoes()
        filtro_op = st.selectbox("⚙️ Operação", ["Todas"] + operacoes, key="filtro_op")
    
    with col3:
        st.write("")
        st.write("")
        if st.button("🔄 Atualizar", key="btn_atualizar"):
            st.rerun()
    
    st.markdown("---")
    
    with st.spinner("Carregando dados..."):
        grid = buscar_grid(data_grid, filtro_op if filtro_op != "Todas" else None)
        
        if grid is not None and not grid.empty:
            # ✅ CORRIGIDO: Usa width='stretch' ao invés de use_container_width
            st.dataframe(
                grid.style.background_gradient(cmap='Greens', axis=None).format("{:.2f}"),
                width='stretch',  # ✅ Largura total
                height=500
            )
            
            st.markdown("---")
            col_stat1, col_stat2, col_stat3 = st.columns(3)
            
            total_geral = grid.loc['Total', 'Total'] if 'Total' in grid.index and 'Total' in grid.columns else 0
            num_equipamentos = len(grid.index) - 1 if 'Total' in grid.index else len(grid.index)
            media_por_equip = total_geral / num_equipamentos if num_equipamentos > 0 else 0
            
            col_stat1.metric("📊 Total Geral", f"{total_geral:.2f}")
            col_stat2.metric("🚜 Equipamentos", num_equipamentos)
            col_stat3.metric("📈 Média/Equipamento", f"{media_por_equip:.2f}")
        else:
            st.info("📭 Nenhum rendimento encontrado para esta data/operação")

# ========================================
# MODO: DASHBOARD
# ========================================
elif st.session_state.modo == "DASHBOARD":
    st.markdown("## 📈 Dashboard")
    st.info("Dashboard em desenvolvimento...")

st.markdown("---")
st.caption(f"👤 {st.session_state.user_email} | 🚜 Geotec Laguna - Rendimentos Operacionais")
