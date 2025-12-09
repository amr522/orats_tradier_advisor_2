// src/components/PositionCard.tsx
import React from 'react';
import Card from '@mui/material/Card';
import CardContent from '@mui/material/CardContent';
import Typography from '@mui/material/Typography';
import Box from '@mui/material/Box';
import Chip from '@mui/material/Chip';
import { Position } from '../types/types';

interface PositionCardProps {
  position: Position;
}

const PositionCard: React.FC<PositionCardProps> = ({ position }) => {
  // Color mapping for P&L percentage
  const getPnlColor = (pnl_pct: number) => {
    if (pnl_pct >= 0) return '#4caf50'; // Green for profit
    return '#f44336'; // Red for loss
  };

  // Color mapping for conviction score
  const getConvictionColor = (conviction: number) => {
    if (conviction >= 80) return '#4caf50'; // Green
    if (conviction >= 70) return '#ff9800'; // Amber
    if (conviction >= 50) return '#ffca28'; // Yellow
    return '#ef5350'; // Red for low conviction
  };

  // Determine if there's been an LLM failure flag in the exit reason
  const hasLLMFailure = position.last_exit_reason && position.last_exit_reason.includes('LLM failed');

  return (
    <Card variant="outlined" sx={{ cursor: 'default', marginBottom: 1 }}>
      <CardContent>
        <Box display="flex" justifyContent="space-between" alignItems="center">
          <Typography variant="h6">{position.symbol}</Typography>
          <Box display="flex" alignItems="center" gap={1}>
            <Chip 
              label={position.pnl_pct != null ? `${(position.pnl_pct * 100).toFixed(2)}%` : 'N/A'}
              sx={{ 
                backgroundColor: position.pnl_pct != null && position.pnl_pct >= 0 ? '#e8f5e8' : '#ffebee',
                color: position.pnl_pct != null && position.pnl_pct >= 0 ? '#2e7d32' : '#c62828' 
              }}
            />
            <Chip
              label={`Conv: ${(position.conviction_now ?? position.conviction_entry).toFixed(1)}`}
              sx={{ 
                backgroundColor: getConvictionColor(position.conviction_now ?? position.conviction_entry),
                color: 'white'
              }}
            />
          </Box>
        </Box>

        <Box display="flex" justifyContent="space-between" mt={1}>
          <Typography variant="body2"><strong>Strategy:</strong> {position.strategy_type}</Typography>
          <Typography variant="body2"><strong>DTE:</strong> {position.dte_current} (entry: {position.dte_at_entry})</Typography>
        </Box>

        <Box display="flex" justifyContent="space-between" mt={1}>
          <Typography variant="body2"><strong>Entry P&L:</strong> ${position.entry_price.toFixed(2)}</Typography>
          <Typography variant="body2"><strong>Current:</strong> ${position.current_price?.toFixed(2) || 'N/A'}</Typography>
        </Box>

        <Box display="flex" justifyContent="space-between" mt={1}>
          <Typography variant="body2"><strong>Qty:</strong> {position.quantity}</Typography>
        </Box>

        {position.last_exit_action && (
          <Box mt={1}>
            <Typography variant="body2" fontWeight="bold">
              Last Exit Action:{' '}
              <Chip
                label={position.last_exit_action}
                variant="filled"
                size="small"
                sx={{
                  backgroundColor: 
                    position.last_exit_action === 'EXIT_NOW' ? '#f44336' : 
                    position.last_exit_action === 'HOLD' ? '#9e9e9e' : 
                    position.last_exit_action === 'AVERAGE_DOWN_ONCE' ? '#ff9800' : 
                    '#2196f3',
                  color: 'white'
                }}
              />
            </Typography>
            
            {position.last_exit_reason && (
              <Box mt={0.5}>
                <Typography variant="caption" color="textSecondary">
                  Reason: {position.last_exit_reason}
                </Typography>
              </Box>
            )}
            
            {/* Yellow badge if LLM failed and fallback was used */}
            {hasLLMFailure && (
              <Box mt={0.5} p={0.5} bgcolor="#fff3e0" borderRadius={1}>
                <Typography variant="caption" color="warning.main">
                  Rule-based exit (LLM failed)
                </Typography>
              </Box>
            )}
          </Box>
        )}

      </CardContent>
    </Card>
  );
};

export default PositionCard;
