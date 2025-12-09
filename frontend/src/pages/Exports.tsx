// src/pages/Exports.tsx
import React, { useState } from 'react';
import Box from '@mui/material/Box';
import Paper from '@mui/material/Paper';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import Select from '@mui/material/Select';
import MenuItem from '@mui/material/MenuItem';
import TextField from '@mui/material/TextField';

import { exportTodayRecommendations, exportHistory } from '../api/api';

const ExportsPage: React.FC = () => {
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [symbol, setSymbol] = useState('');
  const [format, setFormat] = useState<'csv' | 'json'>('csv');
  const [loading, setLoading] = useState(false);

  const handleExportToday = async () => {
    setLoading(true);
    try {
      const response = await exportTodayRecommendations(format);
      
      // Create a downloadable file from the blob response
      const url = window.URL.createObjectURL(response);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `recommendations_${new Date().toISOString().split('T')[0]}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Error exporting recommendations:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleExportHistory = async () => {
    setLoading(true);
    try {
      const response = await exportHistory({
        start_date: startDate,
        end_date: endDate,
        symbol: symbol,
        format: format
      });
      
      // Create a downloadable file
      const blob = new Blob([response], { type: format === 'csv' ? 'text/csv' : 'application/json' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `history_${startDate}_${endDate}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Error exporting history:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box sx={{ flexGrow: 1, padding: 2 }}>
      <Paper elevation={3} sx={{ padding: 2 }}>
        <Typography variant="h5" gutterBottom>Export Data</Typography>
        
        {/* Today's Recommendations Export */}
        <Box mb={3}>
          <Typography variant="h6" gutterBottom>Today's Recommendations</Typography>
          <Box display="flex" flexDirection="row" gap={2} alignItems="center">
            <FormControl sx={{ minWidth: 120 }}>
              <InputLabel>Format</InputLabel>
              <Select
                value={format}
                label="Format"
                onChange={(e) => setFormat(e.target.value as 'csv' | 'json')}
              >
                <MenuItem value="json">JSON</MenuItem>
                <MenuItem value="csv">CSV</MenuItem>
              </Select>
            </FormControl>
            
            <Button 
              variant="contained" 
              onClick={handleExportToday}
              disabled={loading}
            >
              {loading ? 'Exporting...' : 'Export Today\'s Recommendations'}
            </Button>
          </Box>
        </Box>
        
        {/* Historical Data Export */}
        <Box>
          <Typography variant="h6" gutterBottom>Historical Recommendations</Typography>
          
          <Box display="flex" flexDirection="column" gap={2}>
            <Box display="flex" gap={2}>
              <TextField
                label="Start Date"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                InputLabelProps={{ shrink: true }}
              />
              <TextField
                label="End Date"
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                InputLabelProps={{ shrink: true }}
              />
            </Box>
            
            <TextField
              label="Symbol (Optional)"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              placeholder="e.g. SPY, QQQ"
            />
            
            <Box display="flex" flexDirection="row" gap={2} alignItems="center">
              <FormControl sx={{ minWidth: 120 }}>
                <InputLabel>Format</InputLabel>
                <Select
                  value={format}
                  label="Format"
                  onChange={(e) => setFormat(e.target.value as 'csv' | 'json')}
                >
                  <MenuItem value="json">JSON</MenuItem>
                  <MenuItem value="csv">CSV</MenuItem>
                </Select>
              </FormControl>
              
              <Button 
                variant="contained" 
                onClick={handleExportHistory}
                disabled={loading || !startDate || !endDate}
              >
                {loading ? 'Exporting...' : 'Export Historical Data'}
              </Button>
            </Box>
          </Box>
        </Box>
      </Paper>
    </Box>
  );
};

export default ExportsPage;