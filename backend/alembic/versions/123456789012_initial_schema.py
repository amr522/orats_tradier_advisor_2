"""Initial database schema

Revision ID: 123456789012
Revises: 
Create Date: 2025-01-02 14:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers
revision = '123456789012'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Create symbols table
    op.create_table('symbols',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('ticker', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=True),
        sa.Column('type', sa.Text(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('ticker'),
        sa.Index('idx_symbols_type', 'type')
    )

    # Create settings table
    op.create_table('settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('key', sa.Text(), nullable=False),
        sa.Column('value', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('key')
    )

    # Create macro_snapshots table
    op.create_table('macro_snapshots',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('as_of_date', sa.Date(), nullable=False),
        sa.Column('risk_on_off_score', sa.Numeric(5, 2), nullable=False),
        sa.Column('rates_trend_tag', sa.Text(), nullable=False),
        sa.Column('curve_tag', sa.Text(), nullable=False),
        sa.Column('raw_payload', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('as_of_date'),
        sa.Index('idx_macro_snapshots_as_of_date', 'as_of_date')
    )

    # Create sentiment_snapshots table
    op.create_table('sentiment_snapshots',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('symbol_id', sa.Integer(), nullable=False),
        sa.Column('as_of_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('sentiment_score', sa.Numeric(5, 2), nullable=False),
        sa.Column('tone_tag', sa.Text(), nullable=False),
        sa.Column('summary_bullets', postgresql.JSONB(), nullable=True),
        sa.Column('risk_flags', postgresql.JSONB(), nullable=True),
        sa.Column('source_model', sa.Text(), nullable=True),
        sa.Column('raw_request', postgresql.JSONB(), nullable=True),
        sa.Column('raw_response', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['symbol_id'], ['symbols.id'], ondelete='CASCADE'),
        sa.Index('idx_sentiment_snapshots_symbol_time', 'symbol_id', 'as_of_time')
    )

    # Create scans table
    op.create_table('scans',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.Text(), nullable=False),  # SUCCESS, FAILED, PARTIAL
        sa.Column('market_session_tag', sa.Text(), nullable=False),  # REGULAR, PRE, POST, CLOSED
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.Index('idx_scans_started_at', 'started_at')
    )

    # Create recommendations table
    op.create_table('recommendations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('scan_id', sa.Integer(), nullable=False),
        sa.Column('symbol_id', sa.Integer(), nullable=False),
        sa.Column('strategy_type', sa.Text(), nullable=False),  # LONG_CALL, LONG_PUT, BULL_PUT_SPREAD, BEAR_CALL_SPREAD
        sa.Column('direction', sa.Text(), nullable=False),  # bullish, bearish
        sa.Column('expiry_date', sa.Date(), nullable=False),
        sa.Column('dte', sa.Integer(), nullable=False),
        sa.Column('short_strike', sa.Numeric(18, 4), nullable=True),
        sa.Column('long_strike', sa.Numeric(18, 4), nullable=True),
        sa.Column('option_side', sa.Text(), nullable=True),  # call or put (for long trades)
        sa.Column('entry_debit_credit', sa.Numeric(18, 6), nullable=False),
        sa.Column('is_credit', sa.Boolean(), nullable=False),  # TRUE for credit spreads, FALSE for debits/longs
        sa.Column('max_profit', sa.Numeric(18, 6), nullable=False),
        sa.Column('max_loss', sa.Numeric(18, 6), nullable=False),
        sa.Column('breakeven_price', sa.Numeric(18, 6), nullable=True),
        sa.Column('est_pop', sa.Numeric(5, 4), nullable=True),  # probability of profit estimate (0–1)
        sa.Column('margin_required', sa.Numeric(18, 6), nullable=True),  # advisory only
        sa.Column('advisor_component', sa.Numeric(5, 2), nullable=False),  # quant-only score (0–100)
        sa.Column('sentiment_score', sa.Numeric(5, 2), nullable=False),  # latest sentiment (0–100)
        sa.Column('macro_score', sa.Numeric(5, 2), nullable=False),  # macro risk_on_off_score (0–100)
        sa.Column('conviction', sa.Numeric(5, 2), nullable=False),  # final 0–100
        sa.Column('flags', postgresql.JSONB(), nullable=True),  # e.g. ["conflict_news_vs_quant", "leveraged_etf", "don_t_chase_filtered"]
        sa.Column('explanation_short', sa.Text(), nullable=True),  # short text explanation
        sa.Column('explanation_details', postgresql.JSONB(), nullable=True),  # structured explanation (LLM output)
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['scan_id'], ['scans.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['symbol_id'], ['symbols.id'], ondelete='CASCADE'),
        sa.Index('idx_recommendations_scan_id', 'scan_id'),
        sa.Index('idx_recommendations_symbol_expiry', 'symbol_id', 'expiry_date'),
        sa.Index('idx_recommendations_conviction_desc', 'conviction')
    )

    # Create positions table
    op.create_table('positions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('recommendation_id', sa.Integer(), nullable=True),  # Can be null if not from a recommendation
        sa.Column('symbol_id', sa.Integer(), nullable=False),
        sa.Column('strategy_type', sa.Text(), nullable=False),  # same as recommendation
        sa.Column('direction', sa.Text(), nullable=False),  # bullish, bearish
        sa.Column('expiry_date', sa.Date(), nullable=False),
        sa.Column('dte_at_entry', sa.Integer(), nullable=False),  # DTE when position was opened
        sa.Column('dte_current', sa.Integer(), nullable=True),  # updated daily
        sa.Column('quantity', sa.Integer(), nullable=False),  # number of spreads / contracts (positive integer)
        sa.Column('entry_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('entry_price', sa.Numeric(18, 6), nullable=False),  # per-unit debit/credit
        sa.Column('is_credit', sa.Boolean(), nullable=False),  # TRUE for credit spreads, FALSE for debits/longs
        sa.Column('current_price', sa.Numeric(18, 6), nullable=True),  # updated periodically
        sa.Column('pnl_pct', sa.Numeric(7, 3), nullable=True),  # current P&L as % of max loss or premium
        sa.Column('conviction_entry', sa.Numeric(5, 2), nullable=False),  # conviction at entry
        sa.Column('advisor_component_entry', sa.Numeric(5, 2), nullable=False),  # at entry
        sa.Column('sentiment_score_entry', sa.Numeric(5, 2), nullable=False),  # at entry
        sa.Column('macro_score_entry', sa.Numeric(5, 2), nullable=False),  # at entry
        sa.Column('conviction_now', sa.Numeric(5, 2), nullable=True),  # updated periodically
        sa.Column('advisor_component_now', sa.Numeric(5, 2), nullable=True),  # updated periodically
        sa.Column('sentiment_score_now', sa.Numeric(5, 2), nullable=True),  # updated periodically
        sa.Column('macro_score_now', sa.Numeric(5, 2), nullable=True),  # updated periodically
        sa.Column('last_exit_action', sa.Text(), nullable=True),  # 'EXIT_NOW', 'HOLD', 'REDUCE_SIZE', 'AVERAGE_DOWN_ONCE'
        sa.Column('last_exit_reason', sa.Text(), nullable=True),
        sa.Column('last_exit_decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.Text(), nullable=False),  # 'OPEN', 'PARTIALLY_CLOSED', 'CLOSED'
        sa.Column('closed_time', sa.DateTime(timezone=True), nullable=True),
        sa.Column('realized_pnl_pct', sa.Numeric(7, 3), nullable=True),  # realized % on position
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()'), onupdate=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['recommendation_id'], ['recommendations.id'], ondelete='SET NULL'), 
        sa.ForeignKeyConstraint(['symbol_id'], ['symbols.id'], ondelete='CASCADE'),
        sa.Index('idx_positions_symbol_status', 'symbol_id', 'status'),
        sa.Index('idx_positions_expiry_date', 'expiry_date'),
        sa.Index('idx_positions_entry_time_desc', 'entry_time')
    )

    # Create logs table
    op.create_table('logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('level', sa.Text(), nullable=False),  # 'INFO', 'WARNING', 'ERROR'
        sa.Column('source', sa.Text(), nullable=False),  # e.g. 'scheduler', 'orats_client', 'llm_client', etc.
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('details', postgresql.JSONB(), nullable=True),  # structured context (exception info, payloads, identifiers)
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.Index('idx_logs_created_at', 'created_at'),
        sa.Index('idx_logs_level_created_at', 'level', 'created_at')
    )

    # Create llm_calls table (optional, for debugging)
    op.create_table('llm_calls',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('call_type', sa.Text(), nullable=False),  # 'NEWS_SENTIMENT', 'EXIT_DECISION', 'EXPLANATION'
        sa.Column('model_name', sa.Text(), nullable=True),
        sa.Column('symbol_id', sa.Integer(), nullable=True),  # REFERENCES symbols(id) ON DELETE SET NULL
        sa.Column('position_id', sa.Integer(), nullable=True),  # REFERENCES positions(id) ON DELETE SET NULL
        sa.Column('recommendation_id', sa.Integer(), nullable=True),  # REFERENCES recommendations(id) ON DELETE SET NULL
        sa.Column('request_payload', postgresql.JSONB(), nullable=False),
        sa.Column('response_payload', postgresql.JSONB(), nullable=True),
        sa.Column('success', sa.Boolean(), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['symbol_id'], ['symbols.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['position_id'], ['positions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['recommendation_id'], ['recommendations.id'], ondelete='SET NULL'),
        sa.Index('idx_llm_calls_type_created_at', 'call_type', 'created_at'),
        sa.Index('idx_llm_calls_symbol_created_at', 'symbol_id', 'created_at')
    )

    # Insert default settings
    op.execute("""
        INSERT INTO settings (key, value, description) VALUES
        ('min_conviction', '70', 'Minimum conviction threshold for trade recommendations'),
        ('max_new_trades_per_day', '3', 'Maximum new trades per day'),
        ('max_positions_per_symbol', '2', 'Maximum open positions per symbol'),
        ('max_leveraged_spread_positions', '2', 'Maximum leveraged ETF spread positions'),
        ('dte_long_min', '30', 'Minimum DTE for long options'),
        ('dte_long_max', '60', 'Maximum DTE for long options'),
        ('dte_spread_min', '30', 'Minimum DTE for spreads'),
        ('dte_spread_max', '100', 'Maximum DTE for spreads'),
        ('scan_interval_minutes', '15', 'Interval for market scans in minutes'),
        ('sentiment_refresh_minutes', '60', 'Interval for sentiment refresh in minutes'),
        ('min_pop_normal_spread', '0.60', 'Minimum POP for normal credit spreads'),
        ('min_pop_leveraged_spread', '0.70', 'Minimum POP for leveraged ETF credit spreads')
    """)


def downgrade():
    # Drop tables in reverse order to respect foreign key constraints
    op.drop_table('llm_calls')
    op.drop_table('logs')
    op.drop_table('positions')
    op.drop_table('recommendations')
    op.drop_table('scans')
    op.drop_table('sentiment_snapshots')
    op.drop_table('macro_snapshots')
    op.drop_table('settings')
    op.drop_table('symbols')