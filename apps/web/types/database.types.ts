export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[]

export type Database = {
  graphql_public: {
    Tables: {
      [_ in never]: never
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      comparable_outcomes: { Args: { selected: string }; Returns: Json }
      graphql: {
        Args: {
          extensions?: Json
          operationName?: string
          query?: string
          variables?: Json
        }
        Returns: Json
      }
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
  public: {
    Tables: {
      account_cash_flows: {
        Row: {
          amount: number
          id: string
          kind: string
          occurred_on: string
          recorded_at: string
        }
        Insert: {
          amount: number
          id: string
          kind: string
          occurred_on: string
          recorded_at?: string
        }
        Update: {
          amount?: number
          id?: string
          kind?: string
          occurred_on?: string
          recorded_at?: string
        }
        Relationships: []
      }
      benchmark_prices: {
        Row: {
          close: number
          session_date: string
          source: string
          symbol: string
          updated_at: string
        }
        Insert: {
          close: number
          session_date: string
          source: string
          symbol: string
          updated_at?: string
        }
        Update: {
          close?: number
          session_date?: string
          source?: string
          symbol?: string
          updated_at?: string
        }
        Relationships: []
      }
      executions: {
        Row: {
          cumulative_quantity: number
          id: number
          observed_at: string
          order_id: string
          price: number
          quantity: number
          source: string
        }
        Insert: {
          cumulative_quantity: number
          id?: never
          observed_at?: string
          order_id: string
          price: number
          quantity: number
          source?: string
        }
        Update: {
          cumulative_quantity?: number
          id?: never
          observed_at?: string
          order_id?: string
          price?: number
          quantity?: number
          source?: string
        }
        Relationships: [
          {
            foreignKeyName: "executions_order_id_fkey"
            columns: ["order_id"]
            isOneToOne: false
            referencedRelation: "orders"
            referencedColumns: ["id"]
          },
        ]
      }
      feed_checkpoints: {
        Row: {
          complete_through: string
          feed: string
          updated_at: string
        }
        Insert: {
          complete_through: string
          feed: string
          updated_at?: string
        }
        Update: {
          complete_through?: string
          feed?: string
          updated_at?: string
        }
        Relationships: []
      }
      beta_requests: {
        Row: {
          contact_preference: string
          created_at: string
          email: string
          id: string
          workflow: string | null
        }
        Insert: {
          contact_preference: string
          created_at?: string
          email: string
          id?: string
          workflow?: string | null
        }
        Update: {
          contact_preference?: string
          created_at?: string
          email?: string
          id?: string
          workflow?: string | null
        }
        Relationships: []
      }
      feed_gaps: {
        Row: {
          articles_checked: number
          attempts: number
          created_at: string
          ended_at: string
          error: string | null
          feed: string
          id: number
          next_attempt_at: string
          resolved_at: string | null
          resume_from: string | null
          started_at: string
          status: string
        }
        Insert: {
          articles_checked?: number
          attempts?: number
          created_at?: string
          ended_at: string
          error?: string | null
          feed: string
          id?: never
          next_attempt_at?: string
          resolved_at?: string | null
          resume_from?: string | null
          started_at: string
          status?: string
        }
        Update: {
          articles_checked?: number
          attempts?: number
          created_at?: string
          ended_at?: string
          error?: string | null
          feed?: string
          id?: never
          next_attempt_at?: string
          resolved_at?: string | null
          resume_from?: string | null
          started_at?: string
          status?: string
        }
        Relationships: []
      }
      feedback: {
        Row: {
          created_at: string
          did_next: string
          id: string
          may_contact: boolean
          owner_id: string
          would_miss: string | null
        }
        Insert: {
          created_at?: string
          did_next: string
          id?: string
          may_contact?: boolean
          owner_id: string
          would_miss?: string | null
        }
        Update: {
          created_at?: string
          did_next?: string
          id?: string
          may_contact?: boolean
          owner_id?: string
          would_miss?: string | null
        }
        Relationships: []
      }
      market_snapshots: {
        Row: {
          available_at: string | null
          awaiting_features: boolean
          captured_at: string
          feature_attempts: number
          feature_data: Json
          float_shares: number | null
          id: string
          market_adjusted_return: number | null
          market_cap: number | null
          news_event_id: string | null
          next_feature_attempt_at: string
          price: number
          price_change: number | null
          price_observed_at: string | null
          relative_volume: number | null
          ticker: string
          volatility: number | null
          volume: number | null
        }
        Insert: {
          available_at?: string | null
          awaiting_features?: boolean
          captured_at?: string
          feature_attempts?: number
          feature_data?: Json
          float_shares?: number | null
          id?: string
          market_adjusted_return?: number | null
          market_cap?: number | null
          news_event_id?: string | null
          next_feature_attempt_at?: string
          price: number
          price_change?: number | null
          price_observed_at?: string | null
          relative_volume?: number | null
          ticker: string
          volatility?: number | null
          volume?: number | null
        }
        Update: {
          available_at?: string | null
          awaiting_features?: boolean
          captured_at?: string
          feature_attempts?: number
          feature_data?: Json
          float_shares?: number | null
          id?: string
          market_adjusted_return?: number | null
          market_cap?: number | null
          news_event_id?: string | null
          next_feature_attempt_at?: string
          price?: number
          price_change?: number | null
          price_observed_at?: string | null
          relative_volume?: number | null
          ticker?: string
          volatility?: number | null
          volume?: number | null
        }
        Relationships: [
          {
            foreignKeyName: "market_snapshots_news_event_id_fkey"
            columns: ["news_event_id"]
            isOneToOne: true
            referencedRelation: "news_events"
            referencedColumns: ["id"]
          },
        ]
      }
      news_article_revisions: {
        Row: {
          article_id: string
          data: Json
          id: number
          replaced_at: string
        }
        Insert: {
          article_id: string
          data: Json
          id?: never
          replaced_at?: string
        }
        Update: {
          article_id?: string
          data?: Json
          id?: never
          replaced_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "news_article_revisions_article_id_fkey"
            columns: ["article_id"]
            isOneToOne: false
            referencedRelation: "news_articles"
            referencedColumns: ["id"]
          },
        ]
      }
      news_articles: {
        Row: {
          author: string | null
          created_at: string
          event_type: string | null
          id: string
          provider: string
          provider_article_id: string
          provider_updated_at: string | null
          published_at: string
          raw_data: Json | null
          received_at: string
          source: string | null
          summary: string | null
          symbols: string[]
          title: string
          updated_at: string
          url: string
        }
        Insert: {
          author?: string | null
          created_at?: string
          event_type?: string | null
          id?: string
          provider: string
          provider_article_id: string
          provider_updated_at?: string | null
          published_at: string
          raw_data?: Json | null
          received_at?: string
          source?: string | null
          summary?: string | null
          symbols?: string[]
          title: string
          updated_at?: string
          url: string
        }
        Update: {
          author?: string | null
          created_at?: string
          event_type?: string | null
          id?: string
          provider?: string
          provider_article_id?: string
          provider_updated_at?: string | null
          published_at?: string
          raw_data?: Json | null
          received_at?: string
          source?: string | null
          summary?: string | null
          symbols?: string[]
          title?: string
          updated_at?: string
          url?: string
        }
        Relationships: []
      }
      news_events: {
        Row: {
          recovered: boolean
          provider_updated_at: string | null
          article_id: string | null
          author: string | null
          awaiting_signal: boolean
          awaiting_snapshot: boolean
          created_at: string
          event_type: string | null
          id: string
          next_signal_attempt_at: string
          next_snapshot_attempt_at: string
          provider: string
          provider_event_id: string
          published_at: string
          raw_data: Json | null
          received_at: string
          signal_attempts: number
          snapshot_attempts: number
          snapshot_error: string | null
          source: string | null
          summary: string | null
          ticker: string
          title: string
          url: string
        }
        Insert: {
          recovered?: boolean
          provider_updated_at?: string | null
          article_id?: string | null
          author?: string | null
          awaiting_signal?: boolean
          awaiting_snapshot?: boolean
          created_at?: string
          event_type?: string | null
          id?: string
          next_signal_attempt_at?: string
          next_snapshot_attempt_at?: string
          provider: string
          provider_event_id: string
          published_at: string
          raw_data?: Json | null
          received_at?: string
          signal_attempts?: number
          snapshot_attempts?: number
          snapshot_error?: string | null
          source?: string | null
          summary?: string | null
          ticker: string
          title: string
          url: string
        }
        Update: {
          recovered?: boolean
          provider_updated_at?: string | null
          article_id?: string | null
          author?: string | null
          awaiting_signal?: boolean
          awaiting_snapshot?: boolean
          created_at?: string
          event_type?: string | null
          id?: string
          next_signal_attempt_at?: string
          next_snapshot_attempt_at?: string
          provider?: string
          provider_event_id?: string
          published_at?: string
          raw_data?: Json | null
          received_at?: string
          signal_attempts?: number
          snapshot_attempts?: number
          snapshot_error?: string | null
          source?: string | null
          summary?: string | null
          ticker?: string
          title?: string
          url?: string
        }
        Relationships: [
          {
            foreignKeyName: "news_events_article_id_fkey"
            columns: ["article_id"]
            isOneToOne: false
            referencedRelation: "news_articles"
            referencedColumns: ["id"]
          },
        ]
      }
      order_events: {
        Row: {
          filled_quantity: number
          id: number
          occurred_at: string
          order_id: string
          status: string
        }
        Insert: {
          filled_quantity: number
          id?: never
          occurred_at: string
          order_id: string
          status: string
        }
        Update: {
          filled_quantity?: number
          id?: never
          occurred_at?: string
          order_id?: string
          status?: string
        }
        Relationships: [
          {
            foreignKeyName: "order_events_order_id_fkey"
            columns: ["order_id"]
            isOneToOne: false
            referencedRelation: "orders"
            referencedColumns: ["id"]
          },
        ]
      }
      orders: {
        Row: {
          reference_price: number | null
          fee_source: string | null
          fee: number | null
          strategy_version: string | null
          broker_order_id: string | null
          broker_updated_at: string | null
          client_order_id: string
          created_at: string
          entry_order_id: string | null
          error: string | null
          exposure_closed: boolean
          filled_avg_price: number | null
          filled_quantity: number
          id: string
          limit_price: number | null
          purpose: string
          quantity: number
          reason: string
          side: string
          signal_id: string | null
          status: string
          submission_attempts: number
          ticker: string
          updated_at: string
        }
        Insert: {
          reference_price?: number | null
          fee_source?: string | null
          fee?: number | null
          strategy_version?: string | null
          broker_order_id?: string | null
          broker_updated_at?: string | null
          client_order_id: string
          created_at?: string
          entry_order_id?: string | null
          error?: string | null
          exposure_closed?: boolean
          filled_avg_price?: number | null
          filled_quantity?: number
          id?: string
          limit_price?: number | null
          purpose: string
          quantity: number
          reason: string
          side: string
          signal_id?: string | null
          status?: string
          submission_attempts?: number
          ticker: string
          updated_at?: string
        }
        Update: {
          reference_price?: number | null
          fee_source?: string | null
          fee?: number | null
          strategy_version?: string | null
          broker_order_id?: string | null
          broker_updated_at?: string | null
          client_order_id?: string
          created_at?: string
          entry_order_id?: string | null
          error?: string | null
          exposure_closed?: boolean
          filled_avg_price?: number | null
          filled_quantity?: number
          id?: string
          limit_price?: number | null
          purpose?: string
          quantity?: number
          reason?: string
          side?: string
          signal_id?: string | null
          status?: string
          submission_attempts?: number
          ticker?: string
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "orders_entry_order_id_fkey"
            columns: ["entry_order_id"]
            isOneToOne: false
            referencedRelation: "orders"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "orders_signal_id_fkey"
            columns: ["signal_id"]
            isOneToOne: false
            referencedRelation: "signals"
            referencedColumns: ["id"]
          },
        ]
      }
      portfolio_trade_totals: {
        Row: {
          trades_without_fees: number
          net_losses: number
          net_gains: number
          closed_net_pnl: number
          closed_gross_pnl: number
          closed_trades: number
          id: boolean
          realized_pnl: number
          winning_trades: number
        }
        Insert: {
          trades_without_fees?: number
          net_losses?: number
          net_gains?: number
          closed_net_pnl?: number
          closed_gross_pnl?: number
          closed_trades?: number
          id?: boolean
          realized_pnl?: number
          winning_trades?: number
        }
        Update: {
          trades_without_fees?: number
          net_losses?: number
          net_gains?: number
          closed_net_pnl?: number
          closed_gross_pnl?: number
          closed_trades?: number
          id?: boolean
          realized_pnl?: number
          winning_trades?: number
        }
        Relationships: []
      }
      portfolio_history: {
        Row: {
          base_value: number | null
          equity: number | null
          observed_at: string
          profit_loss: number | null
          profit_loss_pct: number | null
          refreshed_at: string
          timeframe: string
        }
        Insert: {
          base_value?: number | null
          equity?: number | null
          observed_at: string
          profit_loss?: number | null
          profit_loss_pct?: number | null
          refreshed_at?: string
          timeframe: string
        }
        Update: {
          base_value?: number | null
          equity?: number | null
          observed_at?: string
          profit_loss?: number | null
          profit_loss_pct?: number | null
          refreshed_at?: string
          timeframe?: string
        }
        Relationships: []
      }
      portfolio_snapshots: {
        Row: {
          missing_marks: number | null
          stale_marks: number | null
          holdings: number | null
          broker_positions: Json
          buying_power: number
          captured_at: string
          cash: number
          equity: number
          history: Json | null
          history_error: string | null
          id: string
          trading_enabled: boolean
        }
        Insert: {
          missing_marks?: number | null
          stale_marks?: number | null
          holdings?: number | null
          broker_positions?: Json
          buying_power: number
          captured_at?: string
          cash: number
          equity: number
          history?: Json | null
          history_error?: string | null
          id?: string
          trading_enabled: boolean
        }
        Update: {
          missing_marks?: number | null
          stale_marks?: number | null
          holdings?: number | null
          broker_positions?: Json
          buying_power?: number
          captured_at?: string
          cash?: number
          equity?: number
          history?: Json | null
          history_error?: string | null
          id?: string
          trading_enabled?: boolean
        }
        Relationships: []
      }
      positions: {
        Row: {
          net_pnl: number
          fees_known: boolean
          fees: number
          avg_entry_price: number
          closed_at: string | null
          entry_order_id: string
          opened_at: string
          quantity: number
          realized_pnl: number
          ticker: string
          updated_at: string
        }
        Insert: {
          fees_known?: boolean
          fees?: number
          avg_entry_price: number
          closed_at?: string | null
          entry_order_id: string
          opened_at: string
          quantity: number
          realized_pnl?: number
          ticker: string
          updated_at?: string
        }
        Update: {
          fees_known?: boolean
          fees?: number
          avg_entry_price?: number
          closed_at?: string | null
          entry_order_id?: string
          opened_at?: string
          quantity?: number
          realized_pnl?: number
          ticker?: string
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "positions_entry_order_id_fkey"
            columns: ["entry_order_id"]
            isOneToOne: true
            referencedRelation: "orders"
            referencedColumns: ["id"]
          },
        ]
      }
      signal_history: {
        Row: {
          data: Json
          id: number
          recorded_at: string
          signal_id: string
        }
        Insert: {
          data: Json
          id?: never
          recorded_at?: string
          signal_id: string
        }
        Update: {
          data?: Json
          id?: never
          recorded_at?: string
          signal_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "signal_history_signal_id_fkey"
            columns: ["signal_id"]
            isOneToOne: false
            referencedRelation: "signals"
            referencedColumns: ["id"]
          },
        ]
      }
      signal_outcomes: {
        Row: {
          event_type: string | null
          session_prices: Json | null
          attempts: number
          available_at: string
          direction: string | null
          horizon_sessions: number
          measured_at: string | null
          next_check_at: string
          outcome_date: string | null
          outcome_price: number | null
          reference_date: string | null
          reference_price: number | null
          return_fraction: number | null
          signal_id: string
          status: string
          strategy_version: string
        }
        Insert: {
          event_type?: string | null
          session_prices?: Json | null
          attempts?: number
          available_at: string
          direction?: string | null
          horizon_sessions?: number
          measured_at?: string | null
          next_check_at: string
          outcome_date?: string | null
          outcome_price?: number | null
          reference_date?: string | null
          reference_price?: number | null
          return_fraction?: number | null
          signal_id: string
          status?: string
          strategy_version: string
        }
        Update: {
          event_type?: string | null
          session_prices?: Json | null
          attempts?: number
          available_at?: string
          direction?: string | null
          horizon_sessions?: number
          measured_at?: string | null
          next_check_at?: string
          outcome_date?: string | null
          outcome_price?: number | null
          reference_date?: string | null
          reference_price?: number | null
          return_fraction?: number | null
          signal_id?: string
          status?: string
          strategy_version?: string
        }
        Relationships: [
          {
            foreignKeyName: "signal_outcomes_signal_id_fkey"
            columns: ["signal_id"]
            isOneToOne: true
            referencedRelation: "signals"
            referencedColumns: ["id"]
          },
        ]
      }
      signal_predictions: {
        Row: {
          assumptions: Json
          decided_at: string
          direction: string | null
          expected_return: number | null
          horizon_days: number | null
          id: number
          inputs: Json
          model_version: string
          probability_profit: number | null
          score: number | null
          signal_id: string
          strategy_version: string
        }
        Insert: {
          assumptions: Json
          decided_at: string
          direction?: string | null
          expected_return?: number | null
          horizon_days?: number | null
          id?: never
          inputs: Json
          model_version: string
          probability_profit?: number | null
          score?: number | null
          signal_id: string
          strategy_version: string
        }
        Update: {
          assumptions?: Json
          decided_at?: string
          direction?: string | null
          expected_return?: number | null
          horizon_days?: number | null
          id?: never
          inputs?: Json
          model_version?: string
          probability_profit?: number | null
          score?: number | null
          signal_id?: string
          strategy_version?: string
        }
        Relationships: [
          {
            foreignKeyName: "signal_predictions_signal_id_fkey"
            columns: ["signal_id"]
            isOneToOne: false
            referencedRelation: "signals"
            referencedColumns: ["id"]
          },
        ]
      }
      signals: {
        Row: {
          strategy_version: string | null
          analysis: Json
          confidence: number | null
          created_at: string
          expected_return: number | null
          id: string
          market_snapshot_id: string | null
          model_version: string
          news_event_id: string | null
          probability_profit: number | null
          score: number | null
          ticker: string
          updated_at: string
        }
        Insert: {
          strategy_version?: string | null
          analysis?: Json
          confidence?: number | null
          created_at?: string
          expected_return?: number | null
          id?: string
          market_snapshot_id?: string | null
          model_version?: string
          news_event_id?: string | null
          probability_profit?: number | null
          score?: number | null
          ticker: string
          updated_at?: string
        }
        Update: {
          strategy_version?: string | null
          analysis?: Json
          confidence?: number | null
          created_at?: string
          expected_return?: number | null
          id?: string
          market_snapshot_id?: string | null
          model_version?: string
          news_event_id?: string | null
          probability_profit?: number | null
          score?: number | null
          ticker?: string
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "signals_market_snapshot_id_fkey"
            columns: ["market_snapshot_id"]
            isOneToOne: false
            referencedRelation: "market_snapshots"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "signals_matching_snapshot_fk"
            columns: ["market_snapshot_id", "news_event_id", "ticker"]
            isOneToOne: false
            referencedRelation: "market_snapshots"
            referencedColumns: ["id", "news_event_id", "ticker"]
          },
          {
            foreignKeyName: "signals_news_event_id_fkey"
            columns: ["news_event_id"]
            isOneToOne: true
            referencedRelation: "news_events"
            referencedColumns: ["id"]
          },
        ]
      }
      trade_skips: {
        Row: {
          decided_at: string
          reason: string
          signal_id: string
        }
        Insert: {
          decided_at?: string
          reason: string
          signal_id: string
        }
        Update: {
          decided_at?: string
          reason?: string
          signal_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "trade_skips_signal_id_fkey"
            columns: ["signal_id"]
            isOneToOne: true
            referencedRelation: "signals"
            referencedColumns: ["id"]
          },
        ]
      }
      usage_consent: {
        Row: {
          allowed: boolean
          changed_at: string
          owner_id: string
        }
        Insert: {
          allowed: boolean
          changed_at?: string
          owner_id: string
        }
        Update: {
          allowed?: boolean
          changed_at?: string
          owner_id?: string
        }
        Relationships: []
      }
      usage_events: {
        Row: {
          created_at: string
          day: string
          event_id: string
          kind: string
          owner_id: string | null
        }
        Insert: {
          created_at?: string
          day: string
          event_id: string
          kind: string
          owner_id?: string | null
        }
        Update: {
          created_at?: string
          day?: string
          event_id?: string
          kind?: string
          owner_id?: string | null
        }
        Relationships: []
      }
      user_sessions: {
        Row: {
          created_at: string
          email: string | null
          expires_at: string
          token_hash: string
          user_id: string | null
        }
        Insert: {
          created_at?: string
          email?: string | null
          expires_at: string
          token_hash: string
          user_id?: string | null
        }
        Update: {
          created_at?: string
          email?: string | null
          expires_at?: string
          token_hash?: string
          user_id?: string | null
        }
        Relationships: []
      }
      watchlist_tickers: {
        Row: {
          added_at: string
          owner_id: string
          ticker: string
          watchlist_id: string
        }
        Insert: {
          added_at?: string
          owner_id: string
          ticker: string
          watchlist_id: string
        }
        Update: {
          added_at?: string
          owner_id?: string
          ticker?: string
          watchlist_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "watchlist_tickers_watchlist_id_owner_id_fkey"
            columns: ["watchlist_id"]
            isOneToOne: false
            referencedRelation: "watchlists"
            referencedColumns: ["id"]
          },
        ]
      }
      watchlists: {
        Row: {
          created_at: string
          id: string
          name: string
          owner_id: string
        }
        Insert: {
          created_at?: string
          id?: string
          name: string
          owner_id: string
        }
        Update: {
          created_at?: string
          id?: string
          name?: string
          owner_id?: string
        }
        Relationships: []
      }
      alert_preferences: {
        Row: {
          direction: string | null
          enabled: boolean
          min_score: number
          owner_id: string
          paused: boolean
          quiet_end: string | null
          quiet_start: string | null
          time_zone: string
          unsubscribe_token: string
          updated_at: string
          watchlist_id: string | null
        }
        Insert: {
          direction?: string | null
          enabled?: boolean
          min_score?: number
          owner_id: string
          paused?: boolean
          quiet_end?: string | null
          quiet_start?: string | null
          time_zone?: string
          unsubscribe_token?: string
          updated_at?: string
          watchlist_id?: string | null
        }
        Update: {
          direction?: string | null
          enabled?: boolean
          min_score?: number
          owner_id?: string
          paused?: boolean
          quiet_end?: string | null
          quiet_start?: string | null
          time_zone?: string
          unsubscribe_token?: string
          updated_at?: string
          watchlist_id?: string | null
        }
        Relationships: [
          {
            foreignKeyName: "alert_preferences_watchlist_id_owner_id_fkey"
            columns: ["watchlist_id"]
            isOneToOne: false
            referencedRelation: "watchlists"
            referencedColumns: ["id"]
          },
        ]
      }
      alerts: {
        Row: {
          attempts: number
          channel: string
          created_at: string
          finished_at: string | null
          id: string
          next_attempt_at: string
          owner_id: string
          reason: string | null
          signal_id: string
          status: string
        }
        Insert: {
          attempts?: number
          channel?: string
          created_at?: string
          finished_at?: string | null
          id?: string
          next_attempt_at?: string
          owner_id: string
          reason?: string | null
          signal_id: string
          status: string
        }
        Update: {
          attempts?: number
          channel?: string
          created_at?: string
          finished_at?: string | null
          id?: string
          next_attempt_at?: string
          owner_id?: string
          reason?: string | null
          signal_id?: string
          status?: string
        }
        Relationships: [
          {
            foreignKeyName: "alerts_signal_id_fkey"
            columns: ["signal_id"]
            isOneToOne: false
            referencedRelation: "signals"
            referencedColumns: ["id"]
          },
        ]
      }
      worker_status: {
        Row: {
          errors_since: string | null
          recent_errors: number
          component: string
          error: string | null
          status: string
          updated_at: string
        }
        Insert: {
          errors_since?: string | null
          recent_errors?: number
          component: string
          error?: string | null
          status: string
          updated_at?: string
        }
        Update: {
          errors_since?: string | null
          recent_errors?: number
          component?: string
          error?: string | null
          status?: string
          updated_at?: string
        }
        Relationships: []
      }
    }
    Views: {
      portfolio_daily_snapshots: {
        Row: {
          buying_power: number | null
          captured_at: string | null
          cash: number | null
          equity: number | null
          id: string | null
          trading_day: string | null
          trading_enabled: boolean | null
        }
        Relationships: []
      }
    }
    Functions: {
      apply_paper_order_state: {
        Args: {
          average_price: number
          broker_id: string
          broker_status: string
          broker_timestamp: string
          cumulative_quantity: number
          local_order_id: string
        }
        Returns: undefined
      }
      pending_signal_events: {
        Args: { batch_size?: number }
        Returns: {
        SetofOptions: {
          article_id: string | null
          author: string | null
          awaiting_signal: boolean
          awaiting_snapshot: boolean
          created_at: string
          event_type: string | null
          from: "*"
          id: string
          isOneToOne: false
          isSetofReturn: true
          next_signal_attempt_at: string
          next_snapshot_attempt_at: string
          provider: string
          provider_event_id: string
          published_at: string
          raw_data: Json | null
          received_at: string
          signal_attempts: number
          snapshot_attempts: number
          snapshot_error: string | null
          source: string | null
          summary: string | null
          ticker: string
          title: string
          to: "news_events"
          url: string
        }[]
        }
      }
      pending_snapshot_events: {
        Args: { batch_size?: number }
        Returns: {
        SetofOptions: {
          article_id: string | null
          author: string | null
          awaiting_signal: boolean
          awaiting_snapshot: boolean
          created_at: string
          event_type: string | null
          from: "*"
          id: string
          isOneToOne: false
          isSetofReturn: true
          next_signal_attempt_at: string
          next_snapshot_attempt_at: string
          provider: string
          provider_event_id: string
          published_at: string
          raw_data: Json | null
          received_at: string
          signal_attempts: number
          snapshot_attempts: number
          snapshot_error: string | null
          source: string | null
          summary: string | null
          ticker: string
          title: string
          to: "news_events"
          url: string
        }[]
        }
      }
      processing_state: {
        Args: { event: Database["public"]["Tables"]["news_events"]["Row"] }
        Returns: string
      }
      news_feed: { Args: { after_id?: string; after_time?: string; row_limit: number }; Returns: Json[] }
      performance_summary: { Args: { from_day: string; to_day: string; version?: string }; Returns: Json }
      portfolio_trade_stats: { Args: never; Returns: Json }
      record_trade_skips: { Args: { since: string; skip_reason: string }; Returns: undefined }
      in_quiet_hours: {
        Args: { at: string; quiet_end: string; quiet_start: string; time_zone: string }
        Returns: boolean
      }
      claim_alerts: {
        Args: { batch_size?: number }
        Returns: { alert_id: string; attempt: number; recipient: string; signal_id: string; unsubscribe_token: string; watchlist: string }[]
      }
      finish_alert: { Args: { alert_id: string; attempt: number; error?: string }; Returns: undefined }
      request_beta: { Args: { contact_preference: string; email: string; workflow?: string }; Returns: undefined }
      record_usage: { Args: { event_id: string; kind: string; owner?: string }; Returns: undefined }
      set_usage_consent: { Args: { allowed: boolean; owner: string }; Returns: undefined }
      usage_summary: { Args: { from_day: string; to_day: string }; Returns: { metric: string; value: number }[] }
      signal_feed: {
        Args: {
          after_id?: string
          after_time?: string
          direction_filter?: string
          from_day?: string
          min_score?: number
          row_limit: number
          row_offset?: number
          ticker_filter?: string
          ticker_list?: string[]
          to_day?: string
        }
        Returns: Json[]
      }
      signal_outcome_groups: {
        Args: { from_time: string; to_time: string; version?: string }
        Returns: {
          direction: string
          gains: number
          return_sum: number
          signals: number
          status: string
          traded: boolean
        }[]
      }
      recovery_backlog: { Args: never; Returns: Json }
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
}

type DatabaseWithoutInternals = Omit<Database, "__InternalSupabase">

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, "public">]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] &
        DefaultSchema["Views"])
    ? (DefaultSchema["Tables"] &
        DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R
      }
      ? R
      : never
    : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I
      }
      ? I
      : never
    : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U
      }
      ? U
      : never
    : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends (DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never) = never,
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
    ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
    : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends (PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never) = never,
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
    ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
    : never

export const Constants = {
  graphql_public: {
    Enums: {},
  },
  public: {
    Enums: {},
  },
} as const

