-- Trading Platform Database Schema (Postgres / Supabase)
-- Multi-tenant from day one: every table scoped by user_id

create extension if not exists pgcrypto;

create table users (
    id uuid primary key default gen_random_uuid(),
    email text unique not null,
    created_at timestamptz not null default now()
);

-- Broker / exchange accounts (MT5, Binance-compatible, etc.)
create table accounts (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references users(id) on delete cascade,
    broker_type text not null check (broker_type in ('mt5', 'binance', 'ccxt_generic')),
    asset_class text not null check (asset_class in ('gold', 'crypto')),
    label text not null,                     -- friendly name, e.g. "MT5 - FTMO Live"
    credentials_encrypted bytea not null,     -- pgcrypto-encrypted JSON blob (api key/secret or MetaApi token)
    is_active boolean not null default true,
    created_at timestamptz not null default now()
);

-- Strategy definitions (all 3 types share this table, differentiated by `strategy_type`)
create table strategies (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references users(id) on delete cascade,
    name text not null,
    strategy_type text not null check (strategy_type in ('indicator', 'custom_script', 'ml_model')),
    config jsonb not null,          -- indicator rules JSON, or script/model reference
    is_active boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- Which strategy runs on which account, and whether it's live or paused
create table strategy_account_links (
    id uuid primary key default gen_random_uuid(),
    strategy_id uuid not null references strategies(id) on delete cascade,
    account_id uuid not null references accounts(id) on delete cascade,
    is_live boolean not null default false,   -- defaults OFF per spec section 8
    max_position_size numeric,
    max_daily_loss numeric,
    created_at timestamptz not null default now(),
    unique (strategy_id, account_id)
);

-- Every order placed (live trades)
create table trades (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references users(id) on delete cascade,
    account_id uuid not null references accounts(id) on delete cascade,
    strategy_id uuid not null references strategies(id) on delete cascade,
    symbol text not null,
    side text not null check (side in ('buy', 'sell')),
    quantity numeric not null,
    entry_price numeric,
    exit_price numeric,
    status text not null check (status in ('open', 'closed', 'error')),
    pnl numeric,
    opened_at timestamptz not null default now(),
    closed_at timestamptz
);

-- Backtest run results
create table backtest_results (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references users(id) on delete cascade,
    strategy_id uuid not null references strategies(id) on delete cascade,
    symbol text not null,
    date_range_start date not null,
    date_range_end date not null,
    equity_curve jsonb,
    win_rate numeric,
    max_drawdown numeric,
    sharpe_ratio numeric,
    trade_list jsonb,
    created_at timestamptz not null default now()
);

-- Per-account / per-strategy risk limits
create table risk_limits (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references users(id) on delete cascade,
    account_id uuid references accounts(id) on delete cascade,
    max_position_size numeric,
    max_daily_loss numeric,
    kill_switch_active boolean not null default false,
    created_at timestamptz not null default now()
);

-- Helpful indexes
create index idx_accounts_user on accounts(user_id);
create index idx_strategies_user on strategies(user_id);
create index idx_trades_user on trades(user_id);
create index idx_trades_account on trades(account_id);
create index idx_backtests_strategy on backtest_results(strategy_id);
