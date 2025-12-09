// src/components/TradeCard.tsx
import React from 'react';
import Card from '@mui/material/Card';
import CardContent from '@mui/material/CardContent';
import Typography from '@mui/material/Typography';
import Box from '@mui/material/Box';
import { Trade } from '../types/types';

interface TradeCardProps {
  trade: Trade;
  onClick?: () => void;
}

const TradeCard: React.FC<TradeCardProps> = ({ trade, onClick }) => {
  // Color mapping for conviction score
  const getConvictionColor = (conviction: number) => {
    if (conviction >= 80) return '#4caf50'; // Green
    if (conviction >= 70) return '#ff9800'; // Amber
    return '#9e9e9e'; // Grey
  };

  // Determine if there's a conflict flag (quant vs sentiment)
  const hasConflictWarning = trade.flags.some(flag => flag.includes('conflict'));

  return (
    <Card 
      variant="outlined" 
      onClick={onClick}
      sx={{ 
        cursor: onClick ? 'pointer' : 'default',
        '&:hover': onClick ? { boxShadow: 3 } : {},
        marginBottom: 1,
        borderLeft: hasConflictWarning ? '5px solid #f44336' : '1px solid', // Red border for conflict
        borderLeftColor: hasConflictWarning ? '#f44336' : 'inherit'
      }}
    >
      <CardContent>
        <Box display="flex" justifyContent="space-between" alignItems="center">
          <Typography variant="h6">{trade.symbol}</Typography>
          <Typography 
            variant="button" 
            sx={{ 
              backgroundColor: getConvictionColor(trade.conviction),
              color: 'white',
              padding: '2px 8px',
              borderRadius: '12px',
              fontSize: '12px',
              fontWeight: 'bold'
            }}
          >
            Conviction: {trade.conviction}
          </Typography>
        </Box>
        
        <Box display="flex" justifyContent="space-between" mt={1}>
          <Typography variant="body2"><strong>Strategy:</strong> {trade.strategy_type}</Typography>
          <Typography variant="body2"><strong>DTE:</strong> {trade.dte}</Typography>
        </Box>
        
        <Box display="flex" justifyContent="space-between" mt={1}>
          <Typography variant="body2"><strong>Expiry:</strong> {trade.expiry_date}</Typography>
          <Typography variant="body2"><strong>POP:</strong> {trade.est_pop ? (trade.est_pop * 100).toFixed(1) + '%' : 'N/A'}</Typography>
        </Box>
        
        <Box display="flex" justifyContent="space-between" mt={1}>
          <Typography variant="body2"><strong>Max Profit:</strong> ${trade.max_profit.toFixed(2)}</Typography>
          <Typography variant="body2"><strong>Max Loss:</strong> ${trade.max_loss.toFixed(2)}</Typography>
        </Box>
        
        {hasConflictWarning && (
          <Box mt={1} p={1} bgcolor="#ffebee" borderRadius={1}>
            <Typography variant="caption" color="error">
              Setup looks good statistically, but news/sentiment is strongly against this direction.
            </Typography>
          </Box>
        )}
        
        {trade.flags.length > 0 && (
          <Box mt={1}>
            {trade.flags.map((flag, idx) => (
              <span key={idx} style={{ 
                display: 'inline-block', 
                backgroundColor: flag.includes('conflict') ? '#ffcdd2' :
                               flag.includes('leveraged') ? '#fff3e0' : 
                               '#e0e0e0',
                color: flag.includes('conflict') ? '#c62828' : '#212121',
                padding: '2px 6px',
                margin: '2px',
                borderRadius: '3px',
                fontSize: '10px'
              }}>
                {flag}
              </span>
            ))}
          </Box>
        )}
      </CardContent>
    </Card>
  );
};

export default TradeCard;