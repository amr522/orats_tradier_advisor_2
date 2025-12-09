// src/components/WarningBanner.tsx
import React from 'react';
import Alert from '@mui/material/Alert';
import AlertTitle from '@mui/material/AlertTitle';
import { Trade } from '../types/types';

interface WarningBannerProps {
  trade?: Trade;
  position?: any; // Would use Position type but keeping generic for now
  variant?: 'conflict' | 'chase' | 'llm_failed' | 'gap_move' | '7_dte_loss';
}

const WarningBanner: React.FC<WarningBannerProps> = ({ trade, position, variant = 'conflict' }) => {
  if (!trade && !position) return null;

  // Determine if there's a conflict flag in trade
  const hasConflict = trade?.flags.some(flag => flag.includes('conflict_news_vs_quant'));
  
  // Determine if LLM failed based on exit reason
  const llmFailed = position?.last_exit_reason?.includes('(LLM failed)');
  
  // Determine if this is 7 DTE loss situation
  const sevenDTELoss = position?.dte_current && position.dte_current <= 7 && position.pnl_pct < 0;

  // Show appropriate banner based on variant
  if (variant === 'conflict' && hasConflict) {
    return (
      <Alert severity="warning" sx={{ marginBottom: 1 }}>
        <AlertTitle>Quant vs Sentiment Conflict</AlertTitle>
        The trade setup looks good statistically, but news/sentiment is strongly against this direction. Consider this red flag carefully.
      </Alert>
    );
  }
  
  if (variant === 'llm_failed' && llmFailed) {
    return (
      <Alert severity="warning" sx={{ marginBottom: 1 }}>
        <AlertTitle>Rule-Based Exit Applied</AlertTitle>
        Original LLM call failed, using rule-based exit logic instead.
      </Alert>
    );
  }
  
  if (variant === '7_dte_loss' && sevenDTELoss) {
    return (
      <Alert severity="error" sx={{ marginBottom: 1 }}>
        <AlertTitle>Urgent Exit Signal</AlertTitle>
        Position is within 7 days to expiry and currently in loss. Applying hard 7 DTE loss rule - exit recommended now.
      </Alert>
    );
  }
  
  if (variant === 'chase' && trade?.flags.some(flag => flag.includes('don_t_chase_filtered'))) {
    return (
      <Alert severity="warning" sx={{ marginBottom: 1 }}>
        <AlertTitle>Don't Chase Warning</AlertTitle>
        This trade might be chasing an overextended move. Exercise caution.
      </Alert>
    );
  }
  
  if (variant === 'gap_move' && position?.is_gap_move) {
    return (
      <Alert severity="info" sx={{ marginBottom: 1 }}>
        <AlertTitle>Gap Move Detected</AlertTitle>
        Overnight gap move detected - exit evaluation was prioritized after market open.
      </Alert>
    );
  }

  return null;
};

export default WarningBanner;