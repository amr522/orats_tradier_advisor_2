// src/pages/Dashboard.tsx
import React, { useState, useEffect, useCallback } from 'react';
import {
  Box,
  Grid,
  Typography,
  Button,
  Paper,
  Slider,
  Chip,
  Divider,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  CircularProgress,
  Alert,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Switch,
  FormControlLabel,
  MenuItem,
  Select,
  InputLabel,
  FormControl,
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';

import {
  getAdvisorTrades,
  getControlStatus,
  toggleScan,
  togglePanic,
  getAdvisorDebug,
  getRecentLogs,
  getOpenPositions,
  getSymbols,
  getHealth,
  HealthStatus,
} from '../api/api';
import { Trade, Position, Log, Symbol as SymbolType, ScanStatus } from '../types/types';

interface DashboardProps {
  themeMode: 'dark' | 'light';
  onToggleTheme: () => void;
}

type Source = 'status' | 'health' | 'trades' | 'positions' | 'logs' | 'debug';

type DashboardError = {
  source: Source;
  message: string;
  status?: number;
};

const leveragedTickers = ['TQQQ', 'SQQQ', 'SPXL'];

const DashboardPage: React.FC<DashboardProps> = ({ themeMode, onToggleTheme }) => {
  const [trades, setTrades] = useState<Trade[]>([]);
  const [positions, setPositions] = useState<Position[]>([]);
  const [logs, setLogs] = useState<Log[]>([]);
  const [symbols, setSymbols] = useState<SymbolType[]>([]);
  const [selectedSymbols, setSelectedSymbols] = useState<string[]>([]);
  const [includeLeveraged, setIncludeLeveraged] = useState<boolean>(true);
  const [maxTrades, setMaxTrades] = useState<number>(5);
  const [minConviction, setMinConviction] = useState<number>(70);
  const [controlStatus, setControlStatus] = useState<ScanStatus | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [debugResult, setDebugResult] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [errorsBySource, setErrorsBySource] = useState<Record<Source, DashboardError | null>>({
    status: null,
    health: null,
    trades: null,
    positions: null,
    logs: null,
    debug: null,
  });

  const normalizeDashboardError = useCallback((err: any, source: Source): DashboardError => {
    const message =
      typeof err?.message === 'string'
        ? err.message
        : typeof err === 'string'
          ? err
          : 'Unknown error';
    return {
      source,
      message,
      status: err?.status,
    };
  }, []);

  const setErrorForSource = useCallback((source: Source, err: DashboardError | null) => {
    setErrorsBySource((prev) => ({
      ...prev,
      [source]: err,
    }));
  }, []);

  const captureError = useCallback(
    (err: any, source: Source) => setErrorForSource(source, normalizeDashboardError(err, source)),
    [normalizeDashboardError, setErrorForSource]
  );

  const loadControl = async () => {
    try {
      const status = await getControlStatus();
      setControlStatus(status);
      setErrorForSource('status', null);
    } catch (err: any) {
      captureError(err, 'status');
    }

    try {
      const healthRes = await getHealth();
      setHealth(healthRes);
      setErrorForSource('health', null);
    } catch (err: any) {
      setHealth(null);
      captureError(err, 'health');
    }
  };

  const loadSymbols = async () => {
    try {
      const res = await getSymbols();
      setSymbols(res.symbols || []);
    } catch (err) {
      console.error(err);
    }
  };

  const loadTrades = useCallback(async () => {
    setLoading(true);
    try {
      const params: any = { min_conviction: minConviction, limit: maxTrades };
      if (selectedSymbols.length === 1) params.symbol = selectedSymbols[0];
      const res = await getAdvisorTrades(params);
      let data: Trade[] = res.trades || [];
      if (!includeLeveraged) {
        data = data.filter((t) => !leveragedTickers.includes(t.symbol));
      }
      if (selectedSymbols.length > 1) {
        data = data.filter((t) => selectedSymbols.includes(t.symbol));
      }
      setTrades(data);
      setErrorForSource('trades', null);
    } catch (err: any) {
      captureError(err, 'trades');
    } finally {
      setLoading(false);
    }
  }, [includeLeveraged, maxTrades, minConviction, selectedSymbols, captureError, setErrorForSource]);

  const loadPositions = async () => {
    try {
      const res = await getOpenPositions({ include_closed: false });
      setPositions(res.positions || []);
      setErrorForSource('positions', null);
    } catch (err: any) {
      captureError(err, 'positions');
    }
  };

  const loadLogs = async () => {
    try {
      const res = await getRecentLogs({ limit: 20 });
      setLogs(res.logs || []);
      setErrorForSource('logs', null);
    } catch (err: any) {
      captureError(err, 'logs');
    }
  };

  useEffect(() => {
    loadControl();
    loadSymbols();
    loadTrades();
    loadPositions();
    loadLogs();
    const logInterval = setInterval(loadLogs, 60000);
    return () => clearInterval(logInterval);
  }, [loadTrades]);

  useEffect(() => {
    loadTrades();
  }, [loadTrades]);

  const handleToggleScan = async () => {
    try {
      const updated = await toggleScan(!(controlStatus?.scan_enabled));
      setControlStatus((prev) => ({ ...(prev || {}), ...updated } as ScanStatus));
      setErrorForSource('status', null);
    } catch (err: any) {
      captureError(err, 'status');
    }
  };

  const handlePanic = async () => {
    try {
      const updated = await togglePanic(!(controlStatus?.panic_mode));
      setControlStatus((prev) => ({ ...(prev || {}), ...updated } as ScanStatus));
      setErrorForSource('status', null);
    } catch (err: any) {
      captureError(err, 'status');
    }
  };

  const runDebug = async () => {
    try {
      const res = await getAdvisorDebug({
        symbols: selectedSymbols.length ? selectedSymbols.join(',') : undefined,
        max_trades: maxTrades,
      });
      setDebugResult(res);
      setErrorForSource('debug', null);
    } catch (err: any) {
      captureError(err, 'debug');
    }
  };

  const filteredTrades = trades.filter((t) => t.conviction >= minConviction);

  const currentErrors = Object.values(errorsBySource).filter(Boolean) as DashboardError[];

  const globalNetworkError = currentErrors.find(
    (e) => e.status === 0 || e.message.toLowerCase().includes('network error'),
  );

  const convictionColor = (conviction: number) => {
    if (conviction >= 80) return '#4caf50';
    if (conviction >= 70) return '#ff9800';
    return '#757575';
  };

  const sentimentColor = () => {
    const macro = controlStatus?.market_open ? '#4caf50' : '#9e9e9e';
    return macro;
  };

  return (
    <Box sx={{ flexGrow: 1, padding: 2 }}>
      {globalNetworkError && (
        <Alert severity="error" sx={{ mb: 2 }}>
          Network error ({globalNetworkError.source}): {globalNetworkError.message}
        </Alert>
      )}

      <Paper elevation={3} sx={{ padding: 2, marginBottom: 2 }}>
        <Grid container spacing={2} alignItems="center">
          <Grid item xs={2}>
            <Typography variant="h6">Market</Typography>
            <Typography variant="subtitle2" color={controlStatus?.market_open ? 'success.main' : 'error'}>
              {controlStatus?.market_open ? 'Open' : 'Closed'}
            </Typography>
          </Grid>
          <Grid item xs={2}>
            <Typography variant="h6">Last Scan</Typography>
            <Typography variant="subtitle2">{controlStatus?.last_scan?.completed_at || 'N/A'}</Typography>
          </Grid>
          <Grid item xs={2}>
            <Typography variant="h6">Risk</Typography>
            <Typography variant="subtitle2" color={sentimentColor()}>Risk {controlStatus?.market_open ? 'On' : 'Off'}</Typography>
          </Grid>
          <Grid item xs={3}>
            <Typography variant="h6">Health</Typography>
            <Box>
              {(['orats', 'tradier', 'fred', 'news', 'llm'] as Array<keyof HealthStatus>).map((key) => {
                const entry = health?.[key];
                const ok = entry?.ok;
                const color = ok === undefined ? 'text.secondary' : ok ? 'success.main' : 'error.main';
                const text = ok === undefined ? 'Unknown' : ok ? 'OK' : 'Fail';
                return (
                  <Box key={key} sx={{ mb: 0.5 }}>
                    <Typography
                      variant="caption"
                      display="block"
                      color={color}
                    >
                      {key.toUpperCase()}: {text}
                    </Typography>
                    {ok === false && entry?.error && (
                      <Typography variant="caption" display="block" color="text.secondary">
                        {entry.error}
                      </Typography>
                    )}
                  </Box>
                );
              })}
            </Box>
          </Grid>
          <Grid item xs={3} textAlign="right">
            <FormControlLabel control={<Switch checked={themeMode === 'dark'} onChange={onToggleTheme} />} label="Dark mode" />
            <Button size="small" variant="outlined" sx={{ ml: 1 }} onClick={loadControl}>Refresh</Button>
          </Grid>
        </Grid>
      </Paper>

      <Grid container spacing={3}>
        <Grid item xs={3}>
          <Paper elevation={3} sx={{ padding: 2, mb: 2 }}>
            <Typography variant="h6" gutterBottom>Filters</Typography>
            <FormControl fullWidth size="small" sx={{ mb: 2 }}>
              <InputLabel>Symbols</InputLabel>
              <Select
                multiple
                value={selectedSymbols}
                label="Symbols"
                onChange={(e) => setSelectedSymbols(typeof e.target.value === 'string' ? e.target.value.split(',') : e.target.value as string[])}
                renderValue={(selected) => (
                  <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
                    {(selected as string[]).map((value) => (
                      <Chip key={value} label={value} size="small" />
                    ))}
                  </Box>
                )}
              >
                {symbols.map((sym) => (
                  <MenuItem key={sym.ticker} value={sym.ticker}>{sym.ticker}</MenuItem>
                ))}
              </Select>
            </FormControl>

            <Typography variant="subtitle2">Max trades per scan: {maxTrades}</Typography>
            <Slider value={maxTrades} onChange={(_, v) => setMaxTrades(v as number)} min={1} max={10} step={1} sx={{ mb: 2 }} />

            <Typography variant="subtitle2">Min conviction: {minConviction}</Typography>
            <Slider value={minConviction} onChange={(_, v) => setMinConviction(v as number)} min={50} max={100} step={5} sx={{ mb: 2 }} />

            <FormControlLabel
              control={<Switch checked={includeLeveraged} onChange={(e) => setIncludeLeveraged(e.target.checked)} />}
              label="Include leveraged ETFs"
            />

            <Divider sx={{ my: 2 }} />
            <Typography variant="h6" gutterBottom>Controls</Typography>
            <Button fullWidth variant="contained" color={controlStatus?.scan_enabled ? 'success' : 'warning'} sx={{ mb: 1 }} onClick={handleToggleScan}>
              Scanning: {controlStatus?.scan_enabled ? 'ON' : 'OFF'}
            </Button>
            <Button fullWidth variant={controlStatus?.panic_mode ? 'contained' : 'outlined'} color={controlStatus?.panic_mode ? 'error' : 'primary'} onClick={handlePanic}>
              Panic: {controlStatus?.panic_mode ? 'ON' : 'OFF'}
            </Button>
            <Button fullWidth sx={{ mt: 2 }} variant="outlined" onClick={runDebug}>Run debug scan</Button>
          </Paper>

          <Paper elevation={3} sx={{ padding: 2 }}>
            <Typography variant="h6" gutterBottom>Logs</Typography>
            <Button size="small" variant="outlined" onClick={loadLogs} sx={{ mb: 1 }}>Refresh logs</Button>
            <Box sx={{ maxHeight: 240, overflowY: 'auto' }}>
              {logs.map((log) => (
                <Box key={log.id} sx={{ mb: 1 }}>
                  <Typography variant="caption" color="text.secondary">{log.created_at}</Typography>
                  <Typography variant="body2">[{log.level}] {log.source}: {log.message}</Typography>
                </Box>
              ))}
              {logs.length === 0 && <Typography variant="body2">No logs</Typography>}
            </Box>
          </Paper>
        </Grid>

        <Grid item xs={6}>
          <Paper elevation={3} sx={{ padding: 2, mb: 2 }}>
            <Grid container alignItems="center" justifyContent="space-between">
              <Typography variant="h6">Top trade ideas</Typography>
              <Button size="small" variant="outlined" onClick={loadTrades}>Refresh</Button>
            </Grid>
            {loading ? (
              <Box sx={{ display: 'flex', justifyContent: 'center', p: 2 }}><CircularProgress size={24} /></Box>
            ) : filteredTrades.length === 0 ? (
              <Typography variant="body2" sx={{ mt: 2 }}>No qualifying trades right now.</Typography>
            ) : (
              <Table size="small" sx={{ mt: 1 }}>
                <TableHead>
                  <TableRow>
                    <TableCell>Symbol</TableCell>
                    <TableCell>Strategy</TableCell>
                    <TableCell>Dir</TableCell>
                    <TableCell>DTE</TableCell>
                    <TableCell>POP</TableCell>
                    <TableCell>Conviction</TableCell>
                    <TableCell>Flags</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {filteredTrades.map((trade) => (
                    <TableRow key={trade.id} sx={{ backgroundColor: convictionColor(trade.conviction), opacity: 0.15 }}>
                      <TableCell>{trade.symbol}</TableCell>
                      <TableCell>{trade.strategy_type}</TableCell>
                      <TableCell>{trade.direction}</TableCell>
                      <TableCell>{trade.dte}</TableCell>
                      <TableCell>{trade.est_pop ? `${(trade.est_pop * 100).toFixed(1)}%` : 'N/A'}</TableCell>
                      <TableCell>
                        <Typography variant="body2" color={convictionColor(trade.conviction)} sx={{ fontWeight: 700 }}>
                          {trade.conviction}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        {trade.flags?.map((flag, idx) => (
                          <Chip key={idx} label={flag} size="small" sx={{ mr: 0.5 }} />
                        ))}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Paper>

          <Paper elevation={3} sx={{ padding: 2 }}>
            <Grid container alignItems="center" justifyContent="space-between">
              <Typography variant="h6">Open positions</Typography>
              <Button size="small" variant="outlined" onClick={loadPositions}>Refresh</Button>
            </Grid>
            {positions.length === 0 ? (
              <Typography variant="body2" sx={{ mt: 1 }}>No open positions</Typography>
            ) : (
              <Table size="small" sx={{ mt: 1 }}>
                <TableHead>
                  <TableRow>
                    <TableCell>Symbol</TableCell>
                    <TableCell>P&L%</TableCell>
                    <TableCell>DTE</TableCell>
                    <TableCell>Conviction</TableCell>
                    <TableCell>Signal</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {positions.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell>{p.symbol}</TableCell>
                      <TableCell sx={{ color: p.pnl_pct && p.pnl_pct >= 0 ? 'success.main' : 'error.main' }}>
                        {p.pnl_pct != null ? `${(p.pnl_pct * 100).toFixed(2)}%` : 'N/A'}
                      </TableCell>
                      <TableCell>{p.dte_current ?? '-'}</TableCell>
                      <TableCell>{p.conviction_now ?? p.conviction_entry}</TableCell>
                      <TableCell>{p.last_exit_action || '-'}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Paper>
        </Grid>

        <Grid item xs={3}>
          <Paper elevation={3} sx={{ p: 2 }}>
            <Typography variant="h6" gutterBottom>Debug scan output</Typography>
            <Button size="small" variant="outlined" onClick={runDebug} sx={{ mb: 1 }}>Run debug scan</Button>
            {debugResult ? (
              <Box sx={{ maxHeight: 500, overflowY: 'auto' }}>
                {Object.entries(debugResult.symbols || {}).map(([sym, info]: any) => (
                  <Accordion key={sym} sx={{ mb: 1 }}>
                    <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                      <Typography>{sym}</Typography>
                    </AccordionSummary>
                    <AccordionDetails>
                      <Typography variant="subtitle2">Rejection reasons</Typography>
                      {(info.rejection_reasons || []).map((r: string, idx: number) => (
                        <Typography key={idx} variant="body2">- {r}</Typography>
                      ))}
                      <Typography variant="subtitle2" sx={{ mt: 1 }}>Selected trades</Typography>
                      {(info.selected_trades || []).map((t: any, idx: number) => (
                        <Typography key={idx} variant="body2">{t.strategy_type} {t.direction} conv {t.conviction}</Typography>
                      ))}
                    </AccordionDetails>
                  </Accordion>
                ))}
              </Box>
            ) : (
              <Typography variant="body2">No debug data yet.</Typography>
            )}
          </Paper>
        </Grid>
      </Grid>

      {currentErrors.length > 0 && (
        <Box sx={{ mt: 2 }}>
          {currentErrors.map((e, idx) => (
            <Typography key={idx} variant="caption" display="block" color="error.main">
              [{e.source}] {e.status !== undefined ? `status ${e.status} – ` : ''}{e.message}
            </Typography>
          ))}
        </Box>
      )}
    </Box>
  );
};

export default DashboardPage;
