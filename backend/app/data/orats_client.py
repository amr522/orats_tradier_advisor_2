import asyncio
import httpx
from typing import List, Dict, Any, Optional
from datetime import date, datetime
from decimal import Decimal
from app.domain.orats_raw import OratsCoreSnapshot, OratsStrikeRow, OratsSummarySnapshot


class ORATSClient:
    """
    Client for ORATS datav2 live API
    Primary source of option greeks, IV/HV, skew, earnings metrics, liquidity & surface quality
    """

    def __init__(self, api_key: str, base_url: str = "https://api.orats.io/datav2/live/", timeout: float = 30.0):
        self.api_key = api_key
        # Normalize base URL to avoid duplicate slashes when joining paths
        self.base_url = base_url.rstrip("/") + "/"
        self.client = httpx.AsyncClient(
            headers={
                "Content-Type": "application/json"
            },
            timeout=timeout
        )

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

    def _build_url(self, path: str) -> str:
        return f"{self.base_url}{path.lstrip('/')}"

    def _auth_params(self) -> Dict[str, Any]:
        return {"token": self.api_key}

    async def get_cores(self, ticker: str) -> List[Dict[str, Any]]:
        """
        Compatibility shim: datav2/live has no separate core endpoint; reuse summaries.
        """
        return await self.get_summaries(ticker)

    async def get_summaries(self, ticker: Optional[str] = None, timeout: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Fetch live summaries for a ticker (or all tickers if none provided).
        """
        params = self._auth_params()
        if ticker:
            params["ticker"] = ticker

        response = await self.client.get(
            self._build_url("summaries"), params=params, timeout=timeout or self.client.timeout
        )
        response.raise_for_status()
        return response.json().get("data", [])

    async def get_strikes(self, ticker: str, expirations: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Fetch live strikes for a ticker. If expirations provided, pass comma-delimited expiry dates.
        """
        params = self._auth_params()
        params["ticker"] = ticker
        if expirations:
            params["expiry"] = expirations

        response = await self.client.get(self._build_url("strikes"), params=params)
        response.raise_for_status()
        return response.json().get("data", [])

    async def get_expirations(self, ticker: str, include: bool = False) -> List[Dict[str, Any]]:
        """
        Fetch available expirations for a ticker.
        """
        params = self._auth_params()
        params["ticker"] = ticker
        if include:
            params["include"] = "true"

        response = await self.client.get(self._build_url("expirations"), params=params)
        response.raise_for_status()
        return response.json().get("data", [])

    async def get_monies_implied(self, ticker: str) -> List[Dict[str, Any]]:
        """
        Fetch implied monies snapshot for a ticker.
        """
        params = self._auth_params()
        params["ticker"] = ticker

        response = await self.client.get(self._build_url("monies/implied"), params=params)
        response.raise_for_status()
        return response.json().get("data", [])

    async def fetch_orats_data(self, ticker: str, date_str: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch summaries, strikes, monies, and expirations for a ticker (concurrently).
        The legacy 'cores' payload is mapped to summaries for compatibility.
        """
        summaries_task = self.get_summaries(ticker)
        strikes_task = self.get_strikes(ticker)
        expirations_task = self.get_expirations(ticker)
        monies_task = self.get_monies_implied(ticker)

        summaries_data, strikes_data, expirations_data, monies_data = await asyncio.gather(
            summaries_task, strikes_task, expirations_task, monies_task, return_exceptions=True
        )

        results = {}
        if not isinstance(summaries_data, Exception):
            results["summaries"] = summaries_data
            # Use summaries as the best available replacement for the old cores payload
            results["cores"] = summaries_data
        if not isinstance(strikes_data, Exception):
            results["strikes"] = strikes_data
        if not isinstance(expirations_data, Exception):
            results["expirations"] = expirations_data
        if not isinstance(monies_data, Exception):
            results["monies"] = monies_data

        return results

    async def fetch_orats_data(self, ticker: str, date_str: Optional[str] = None) -> Dict[str, Any]:
        """
        Fetch all necessary ORATS data for a ticker
        """
        # In a real implementation, we'd make these calls concurrently
        cores_task = self.get_cores(ticker, date_str)
        summaries_task = self.get_summaries(ticker, date_str)
        strikes_task = self.get_strikes(ticker, date_str)

        cores_data, summaries_data, strikes_data = await asyncio.gather(
            cores_task, summaries_task, strikes_task, return_exceptions=True
        )

        # Handle any exceptions that occurred during the concurrent requests
        results = {}
        if not isinstance(cores_data, Exception):
            results["cores"] = cores_data
        if not isinstance(summaries_data, Exception):
            results["summaries"] = summaries_data
        if not isinstance(strikes_data, Exception):
            results["strikes"] = strikes_data

        return results

    def parse_core_snapshot(self, core_data: Dict[str, Any]) -> OratsCoreSnapshot:
        """
        Parse raw core data into OratsCoreSnapshot dataclass
        """
        # Normalize None values to 0 to avoid Decimal parsing errors when live payloads omit fields
        core_data = {k: (v if v is not None else 0) for k, v in (core_data or {}).items()}
        # The keys in the raw data map to the fields in OratsCoreSnapshot
        # This is a simplified parsing - in reality, you'd need to map each field properly
        return OratsCoreSnapshot(
            ticker=core_data.get("ticker", ""),
            trade_date=self._parse_date(core_data.get("tradeDate")),
            asset_type=core_data.get("assetType", 0),
            prior_cls=Decimal(str(core_data.get("priorCls", 0))),
            px_atm_iv=Decimal(str(core_data.get("pxAtmIv", 0))),
            mkt_cap=Decimal(str(core_data.get("mktCap", 0))) if core_data.get("mktCap") else None,
            c_volu=core_data.get("cVolu", 0),
            c_oi=core_data.get("cOi", 0),
            p_volu=core_data.get("pVolu", 0),
            p_oi=core_data.get("pOi", 0),
            or_fcst_20d=Decimal(str(core_data.get("orFcst20d", 0))),
            or_iv_fcst_20d=Decimal(str(core_data.get("orIvFcst20d", 0))),
            or_fcst_inf=Decimal(str(core_data.get("orFcstInf", 0))),
            or_iv_xern_20d=Decimal(str(core_data.get("orIvXern20d", 0))),
            or_iv_xern_inf=Decimal(str(core_data.get("orIvXernInf", 0))),
            iv_200_ma=Decimal(str(core_data.get("iv200Ma", 0))),
            atm_iv_m1=Decimal(str(core_data.get("atmIvM1", 0))),
            atm_fit_iv_m1=Decimal(str(core_data.get("atmFitIvM1", 0))),
            atm_fcst_iv_m1=Decimal(str(core_data.get("atmFcstIvM1", 0))),
            dt_ex_m1=core_data.get("dtExM1", 0),
            atm_iv_m2=Decimal(str(core_data.get("atmIvM2", 0))),
            atm_fit_iv_m2=Decimal(str(core_data.get("atmFitIvM2", 0))),
            atm_fcst_iv_m2=Decimal(str(core_data.get("atmFcstIvM2", 0))),
            dt_ex_m2=core_data.get("dtExM2", 0),
            atm_iv_m3=Decimal(str(core_data.get("atmIvM3", 0))),
            atm_fit_iv_m3=Decimal(str(core_data.get("atmFitIvM3", 0))),
            atm_fcst_iv_m3=Decimal(str(core_data.get("atmFcstIvM3", 0))),
            dt_ex_m3=core_data.get("dtExM3", 0),
            atm_iv_m4=Decimal(str(core_data.get("atmIvM4", 0))),
            atm_fit_iv_m4=Decimal(str(core_data.get("atmFitIvM4", 0))),
            atm_fcst_iv_m4=Decimal(str(core_data.get("atmFcstIvM4", 0))),
            dt_ex_m4=core_data.get("dtExM4", 0),
            i_rate_5wk=Decimal(str(core_data.get("iRate5wk", 0))),
            i_rate_lt=Decimal(str(core_data.get("iRateLt", 0))),
            px_1k_gam=Decimal(str(core_data.get("px1kGam", 0))),
            vol_of_vol=Decimal(str(core_data.get("volOfVol", 0))),
            vol_of_ivol=Decimal(str(core_data.get("volOfIvol", 0))),
            slope=Decimal(str(core_data.get("slope", 0))),
            slope_inf=Decimal(str(core_data.get("slopeInf", 0))),
            slope_fcst=Decimal(str(core_data.get("slopeFcst", 0))),
            slope_fcst_inf=Decimal(str(core_data.get("slopeFcstInf", 0))),
            deriv=Decimal(str(core_data.get("deriv", 0))),
            deriv_inf=Decimal(str(core_data.get("derivInf", 0))),
            deriv_fcst=Decimal(str(core_data.get("derivFcst", 0))),
            deriv_fcst_inf=Decimal(str(core_data.get("derivFcstInf", 0))),
            mkt_width_vol=Decimal(str(core_data.get("mktWidthVol", 0))),
            mkt_width_vol_inf=Decimal(str(core_data.get("mktWidthVolInf", 0))),
            iv_earn_return=Decimal(str(core_data.get("ivEarnReturn", 0))),
            fcst_r2=Decimal(str(core_data.get("fcstR2", 0))),
            fcst_r2_imp=Decimal(str(core_data.get("fcstR2Imp", 0))),
            stk_volu=core_data.get("stkVolu", 0),
            avg_opt_volu_20d=core_data.get("avgOptVolu20d", 0),
            sector=core_data.get("sector"),
            or_hv_1d=Decimal(str(core_data.get("orHv1d", 0))),
            or_hv_5d=Decimal(str(core_data.get("orHv5d", 0))),
            or_hv_10d=Decimal(str(core_data.get("orHv10d", 0))),
            or_hv_20d=Decimal(str(core_data.get("orHv20d", 0))),
            or_hv_60d=Decimal(str(core_data.get("orHv60d", 0))),
            or_hv_90d=Decimal(str(core_data.get("orHv90d", 0))),
            or_hv_120d=Decimal(str(core_data.get("orHv120d", 0))),
            or_hv_252d=Decimal(str(core_data.get("orHv252d", 0))),
            or_hv_500d=Decimal(str(core_data.get("orHv500d", 0))),
            or_hv_1000d=Decimal(str(core_data.get("orHv1000d", 0))),
            cls_hv_5d=Decimal(str(core_data.get("clsHv5d", 0))),
            cls_hv_10d=Decimal(str(core_data.get("clsHv10d", 0))),
            cls_hv_20d=Decimal(str(core_data.get("clsHv20d", 0))),
            cls_hv_60d=Decimal(str(core_data.get("clsHv60d", 0))),
            cls_hv_90d=Decimal(str(core_data.get("clsHv90d", 0))),
            cls_hv_120d=Decimal(str(core_data.get("clsHv120d", 0))),
            cls_hv_252d=Decimal(str(core_data.get("clsHv252d", 0))),
            cls_hv_500d=Decimal(str(core_data.get("clsHv500d", 0))),
            cls_hv_1000d=Decimal(str(core_data.get("clsHv1000d", 0))),
            iv_20d=Decimal(str(core_data.get("iv20d", 0))),
            iv_30d=Decimal(str(core_data.get("iv30d", 0))),
            iv_60d=Decimal(str(core_data.get("iv60d", 0))),
            iv_90d=Decimal(str(core_data.get("iv90d", 0))),
            iv_6m=Decimal(str(core_data.get("iv6m", 0))),
            cls_px_1w=Decimal(str(core_data.get("clsPx1w", 0))),
            stk_px_chng_1wk=Decimal(str(core_data.get("stkPxChng1wk", 0))),
            cls_px_1m=Decimal(str(core_data.get("clsPx1m", 0))),
            stk_px_chng_1m=Decimal(str(core_data.get("stkPxChng1m", 0))),
            cls_px_6m=Decimal(str(core_data.get("clsPx6m", 0))),
            stk_px_chng_6m=Decimal(str(core_data.get("stkPxChng6m", 0))),
            cls_px_1y=Decimal(str(core_data.get("clsPx1y", 0))),
            stk_px_chng_1y=Decimal(str(core_data.get("stkPxChng1y", 0))),
            div_freq=core_data.get("divFreq"),
            div_yield=Decimal(str(core_data.get("divYield", 0))) if core_data.get("divYield") else None,
            div_grwth=Decimal(str(core_data.get("divGrwth", 0))) if core_data.get("divGrwth") else None,
            div_amt=Decimal(str(core_data.get("divAmt", 0))) if core_data.get("divAmt") else None,
            next_ern=self._parse_date(core_data.get("nextErn")) if core_data.get("nextErn") else None,
            last_ern=self._parse_date(core_data.get("lastErn")) if core_data.get("lastErn") else None,
            last_ern_tod=core_data.get("lastErnTod"),
            abs_avg_ern_mv=Decimal(str(core_data.get("absAvgErnMv", 0))),
            implied_iee=Decimal(str(core_data.get("impliedIee", 0))),
            days_to_next_ern=core_data.get("daysToNextErn"),
            tk_over=core_data.get("tkOver", 0),
            etf_incl=core_data.get("etfIncl"),
            best_etf=core_data.get("bestEtf"),
            sector_name=core_data.get("sectorName"),
            correl_spy_1m=Decimal(str(core_data.get("correlSpy1m", 0))),
            correl_spy_1y=Decimal(str(core_data.get("correlSpy1y", 0))),
            correl_etf_1m=Decimal(str(core_data.get("correlEtf1m", 0))),
            correl_etf_1y=Decimal(str(core_data.get("correlEtf1y", 0))),
            beta_1m=Decimal(str(core_data.get("beta1m", 0))),
            beta_1y=Decimal(str(core_data.get("beta1y", 0))),
            iv_pctile_1m=Decimal(str(core_data.get("ivPctile1m", 0))),
            iv_pctile_1y=Decimal(str(core_data.get("ivPctile1y", 0))),
            iv_pctile_spy=Decimal(str(core_data.get("ivPctileSpy", 0))),
            iv_pctile_etf=Decimal(str(core_data.get("ivPctileEtf", 0))),
            iv_stdv_mean=Decimal(str(core_data.get("ivStdvMean", 0))),
            iv_stdv_1y=Decimal(str(core_data.get("ivStdv1y", 0))),
            iv_spy_ratio=Decimal(str(core_data.get("ivSpyRatio", 0))),
            iv_spy_ratio_avg_1m=Decimal(str(core_data.get("ivSpyRatioAvg1m", 0))),
            iv_spy_ratio_avg_1y=Decimal(str(core_data.get("ivSpyRatioAvg1y", 0))),
            iv_spy_ratio_stdv_1y=Decimal(str(core_data.get("ivSpyRatioStdv1y", 0))),
            iv_etf_ratio=Decimal(str(core_data.get("ivEtfRatio", 0))),
            iv_etf_ratio_avg_1m=Decimal(str(core_data.get("ivEtfRatioAvg1m", 0))),
            iv_etf_ratio_avg_1y=Decimal(str(core_data.get("ivEtfRatioAvg1y", 0))),
            iv_etf_ratio_stdv_1y=Decimal(str(core_data.get("ivEtFratioStdv1y", 0))),
            iv_hv_xern_ratio=Decimal(str(core_data.get("ivHvXernRatio", 0))),
            iv_hv_xern_ratio_1m=Decimal(str(core_data.get("ivHvXernRatio1m", 0))),
            iv_hv_xern_ratio_1y=Decimal(str(core_data.get("ivHvXernRatio1y", 0))),
            iv_hv_xern_ratio_stdv_1y=Decimal(str(core_data.get("ivHvXernRatioStdv1y", 0))),
            etf_iv_hv_xern_ratio=Decimal(str(core_data.get("etfIvHvXernRatio", 0))),
            etf_iv_hv_xern_ratio_1m=Decimal(str(core_data.get("etfIvHvXernRatio1m", 0))),
            etf_iv_hv_xern_ratio_1y=Decimal(str(core_data.get("etfIvHvXernRatio1y", 0))),
            etf_iv_hv_xern_ratio_stdv_1y=Decimal(str(core_data.get("etfIvHvXernRatioStdv1y", 0))),
            slope_pctile=Decimal(str(core_data.get("slopepctile", 0))),
            slope_avg_1m=Decimal(str(core_data.get("slopeavg1m", 0))),
            slope_avg_1y=Decimal(str(core_data.get("slopeavg1y", 0))),
            slope_stdv_1y=Decimal(str(core_data.get("slopeStdv1y", 0))),
            etf_slope_ratio=Decimal(str(core_data.get("etfSlopeRatio", 0))),
            etf_slope_ratio_avg_1m=Decimal(str(core_data.get("etfSlopeRatioAvg1m", 0))),
            etf_slope_ratio_avg_1y=Decimal(str(core_data.get("etfSlopeRatioAvg1y", 0))),
            etf_slope_ratio_avg_stdv_1y=Decimal(str(core_data.get("etfSlopeRatioAvgStdv1y", 0))),
            implied_r2=Decimal(str(core_data.get("impliedR2", 0))),
            contango=Decimal(str(core_data.get("contango", 0))),
            next_div=Decimal(str(core_data.get("nextDiv", 0))) if core_data.get("nextDiv") else None,
            implied_next_div=Decimal(str(core_data.get("impliedNextDiv", 0))) if core_data.get("impliedNextDiv") else None,
            ann_act_div=Decimal(str(core_data.get("annActDiv", 0))) if core_data.get("annActDiv") else None,
            ann_idiv=Decimal(str(core_data.get("annIdiv", 0))) if core_data.get("annIdiv") else None,
            borrow_30=Decimal(str(core_data.get("borrow30", 0))),
            borrow_2yr=Decimal(str(core_data.get("borrow2yr", 0))),
            error=Decimal(str(core_data.get("error", 0))),
            confidence=Decimal(str(core_data.get("confidence", 0))),
            px_cls=Decimal(str(core_data.get("pxCls", 0))),
            wks_next_ern=Decimal(str(core_data.get("wksNextErn", 0))) if core_data.get("wksNextErn") else None,
            avg_opt_volu_20d_raw=core_data.get("avgOptVolu20d", 0),
            oi=core_data.get("oi", 0),
            atm_iv_m1_raw=Decimal(str(core_data.get("atmIvM1", 0))),
            dt_ex_m1_raw=core_data.get("dtExM1", 0),
            atm_iv_m2_raw=Decimal(str(core_data.get("atmIvM2", 0))),
            dt_ex_m2_raw=core_data.get("dtExm2", 0),
            atm_iv_m3_raw=Decimal(str(core_data.get("atmIvM3", 0))),
            dt_ex_m3_raw=core_data.get("dtExM3", 0),
            atm_iv_m4_raw=Decimal(str(core_data.get("atmIvM4", 0))),
            dt_ex_m4_raw=core_data.get("dtExM4", 0),
            or_hv_xern_5d=Decimal(str(core_data.get("orHvXern5d", 0))),
            or_hv_xern_10d=Decimal(str(core_data.get("orHvXern10d", 0))),
            or_hv_xern_20d=Decimal(str(core_data.get("orHvXern20d", 0))),
            or_hv_xern_60d=Decimal(str(core_data.get("orHvXern60d", 0))),
            or_hv_xern_90d=Decimal(str(core_data.get("orHvXern90d", 0))),
            or_hv_xern_120d=Decimal(str(core_data.get("orHvXern120d", 0))),
            or_hv_xern_252d=Decimal(str(core_data.get("orHvXern252d", 0))),
            or_hv_xern_500d=Decimal(str(core_data.get("orHvXern500d", 0))),
            or_hv_xern_1000d=Decimal(str(core_data.get("orHvXern1000d", 0))),
            cls_hv_xern_5d=Decimal(str(core_data.get("clsHvXern5d", 0))),
            cls_hv_xern_10d=Decimal(str(core_data.get("clsHvXern10d", 0))),
            cls_hv_xern_20d=Decimal(str(core_data.get("clsHvXern20d", 0))),
            cls_hv_xern_60d=Decimal(str(core_data.get("clsHvXern60d", 0))),
            cls_hv_xern_90d=Decimal(str(core_data.get("clsHvXern90d", 0))),
            cls_hv_xern_120d=Decimal(str(core_data.get("clsHvXern120d", 0))),
            cls_hv_xern_252d=Decimal(str(core_data.get("clsHvXern252d", 0))),
            cls_hv_xern_500d=Decimal(str(core_data.get("clsHvXern500d", 0))),
            cls_hv_xern_1000d=Decimal(str(core_data.get("clsHvXern1000d", 0))),
            iv_10d=Decimal(str(core_data.get("iv10d", 0))),
            iv_20d_raw=Decimal(str(core_data.get("iv20d", 0))),
            iv_30d_raw=Decimal(str(core_data.get("iv30d", 0))),
            iv_60d_raw=Decimal(str(core_data.get("iv60d", 0))),
            iv_90d_raw=Decimal(str(core_data.get("iv90d", 0))),
            iv_6m_raw=Decimal(str(core_data.get("iv6m", 0))),
            iv_1yr=Decimal(str(core_data.get("iv1yr", 0))),
            slope_raw=Decimal(str(core_data.get("slope", 0))),
            fcst_slope=Decimal(str(core_data.get("fcstSlope", 0))),
            fcst_ern_effct=Decimal(str(core_data.get("fcstErnEffct", 0))),
            abs_avg_ern_mv_raw=Decimal(str(core_data.get("absAvgErnMv", 0))),
            ern_mv_stdv=Decimal(str(core_data.get("ernMvStdv", 0))),
            implied_ee=Decimal(str(core_data.get("impliedEe", 0))),
            imp_ern_mv=Decimal(str(core_data.get("impErnMv", 0))),
            imp_mth2_ern_mv=Decimal(str(core_data.get("impMth2ErnMv", 0))),
            fair_vol_90d=Decimal(str(core_data.get("fairVol90d", 0))),
            fair_xiee_vol_90d=Decimal(str(core_data.get("fairXieeVol90d", 0))),
            fair_mth2_xiee_vol_90d=Decimal(str(core_data.get("fairMth2XieeVol90d", 0))),
            imp_ern_mv_90d=Decimal(str(core_data.get("impErnMv90d", 0))),
            imp_ern_mv_mth2_90d=Decimal(str(core_data.get("impErnMvMth290d", 0))),
            ex_ern_iv_10d=Decimal(str(core_data.get("exErnIv10d", 0))),
            ex_ern_iv_20d=Decimal(str(core_data.get("exErnIv20d", 0))),
            ex_ern_iv_30d=Decimal(str(core_data.get("exErnIv30d", 0))),
            ex_ern_iv_60d=Decimal(str(core_data.get("exErnIv60d", 0))),
            ex_ern_iv_90d=Decimal(str(core_data.get("exErnIv90d", 0))),
            ex_ern_iv_6m=Decimal(str(core_data.get("exErnIv6m", 0))),
            ex_ern_iv_1yr=Decimal(str(core_data.get("exErnIv1yr", 0))),
            updated_at=self._parse_datetime(core_data.get("updatedAt"))
        )

    def parse_summary_snapshot(self, summary_data: Dict[str, Any]) -> OratsSummarySnapshot:
        """
        Parse raw summary data into OratsSummarySnapshot dataclass
        """
        summary_data = {k: (v if v is not None else 0) for k, v in (summary_data or {}).items()}
        return OratsSummarySnapshot(
            ticker=summary_data.get("ticker", ""),
            trade_date=self._parse_date(summary_data.get("tradeDate")),
            stock_price=Decimal(str(summary_data.get("stockPrice", 0))),
            ann_act_div=Decimal(str(summary_data.get("annActDiv", 0))) if summary_data.get("annActDiv") else None,
            ann_idiv=Decimal(str(summary_data.get("annIdiv", 0))) if summary_data.get("annIdiv") else None,
            borrow_30=Decimal(str(summary_data.get("borrow30", 0))),
            borrow_2y=Decimal(str(summary_data.get("borrow2y", 0))),
            confidence=Decimal(str(summary_data.get("confidence", 0))),
            ex_ern_iv_10d=Decimal(str(summary_data.get("exErnIv10d", 0))),
            ex_ern_iv_20d=Decimal(str(summary_data.get("exErnIv20d", 0))),
            ex_ern_iv_30d=Decimal(str(summary_data.get("exErnIv30d", 0))),
            ex_ern_iv_60d=Decimal(str(summary_data.get("exErnIv60d", 0))),
            ex_ern_iv_90d=Decimal(str(summary_data.get("exErnIv90d", 0))),
            ex_ern_iv_6m=Decimal(str(summary_data.get("exErnIv6m", 0))),
            ex_ern_iv_1y=Decimal(str(summary_data.get("exErnIv1y", 0))),
            iee_earn_effect=Decimal(str(summary_data.get("ieeEarnEffect", 0))),
            implied_move=Decimal(str(summary_data.get("impliedMove", 0))),
            implied_next_div=Decimal(str(summary_data.get("impliedNextDiv", 0))) if summary_data.get("impliedNextDiv") else None,
            iv_10d=Decimal(str(summary_data.get("iv10d", 0))),
            iv_20d=Decimal(str(summary_data.get("iv20d", 0))),
            iv_30d=Decimal(str(summary_data.get("iv30d", 0))),
            iv_60d=Decimal(str(summary_data.get("iv60d", 0))),
            iv_90d=Decimal(str(summary_data.get("iv90d", 0))),
            iv_6m=Decimal(str(summary_data.get("iv6m", 0))),
            iv_1y=Decimal(str(summary_data.get("iv1y", 0))),
            mw_adj_30=Decimal(str(summary_data.get("mwAdj30", 0))),
            mw_adj_2y=Decimal(str(summary_data.get("mwAdj2y", 0))),
            next_div=Decimal(str(summary_data.get("nextDiv", 0))) if summary_data.get("nextDiv") else None,
            r_drv_30=Decimal(str(summary_data.get("rDrv30", 0))),
            r_drv_2y=Decimal(str(summary_data.get("rDrv2y", 0))),
            r_slp_30=Decimal(str(summary_data.get("rSlp30", 0))),
            r_slp_2y=Decimal(str(summary_data.get("rSlp2y", 0))),
            r_vol_30=Decimal(str(summary_data.get("rVol30", 0))),
            r_vol_2y=Decimal(str(summary_data.get("rVol2y", 0))),
            rip_raw=Decimal(str(summary_data.get("rip", 0))),
            risk_free_30=Decimal(str(summary_data.get("riskFree30", 0))),
            risk_free_2y=Decimal(str(summary_data.get("riskFree2y", 0))),
            skewing=Decimal(str(summary_data.get("skewing", 0))),
            contango_raw=Decimal(str(summary_data.get("contango", 0))),
            total_error_conf=Decimal(str(summary_data.get("totalErrorConf", 0))),
            dlt_5_iv_10d=Decimal(str(summary_data.get("dlt5Iv10d", 0))),
            dlt_5_iv_20d=Decimal(str(summary_data.get("dlt5Iv20d", 0))),
            dlt_5_iv_30d=Decimal(str(summary_data.get("dlt5Iv30d", 0))),
            dlt_5_iv_60d=Decimal(str(summary_data.get("dlt5Iv60d", 0))),
            dlt_5_iv_90d=Decimal(str(summary_data.get("dlt5Iv90d", 0))),
            dlt_5_iv_6m=Decimal(str(summary_data.get("dlt5Iv6m", 0))),
            dlt_5_iv_1y=Decimal(str(summary_data.get("dlt5Iv1y", 0))),
            ex_ern_dlt_5_iv_10d=Decimal(str(summary_data.get("exErnDlt5Iv10d", 0))),
            ex_ern_dlt_5_iv_20d=Decimal(str(summary_data.get("exErnDlt5Iv20d", 0))),
            ex_ern_dlt_5_iv_30d=Decimal(str(summary_data.get("exErnDlt5Iv30d", 0))),
            ex_ern_dlt_5_iv_60d=Decimal(str(summary_data.get("exErnDlt5Iv60d", 0))),
            ex_ern_dlt_5_iv_90d=Decimal(str(summary_data.get("exErnDlt5Iv90d", 0))),
            ex_ern_dlt_5_iv_6m=Decimal(str(summary_data.get("exErnDlt5Iv6m", 0))),
            ex_ern_dlt_5_iv_1y=Decimal(str(summary_data.get("exErnDlt5Iv1y", 0))),
            dlt_25_iv_10d=Decimal(str(summary_data.get("dlt25Iv10d", 0))),
            dlt_25_iv_20d=Decimal(str(summary_data.get("dlt25Iv20d", 0))),
            dlt_25_iv_30d=Decimal(str(summary_data.get("dlt25Iv30d", 0))),
            dlt_25_iv_60d=Decimal(str(summary_data.get("dlt25Iv60d", 0))),
            dlt_25_iv_90d=Decimal(str(summary_data.get("dlt25Iv90d", 0))),
            dlt_25_iv_6m=Decimal(str(summary_data.get("dlt25Iv6m", 0))),
            dlt_25_iv_1y=Decimal(str(summary_data.get("dlt25Iv1y", 0))),
            ex_ern_dlt_25_iv_10d=Decimal(str(summary_data.get("exErnDlt25Iv10d", 0))),
            ex_ern_dlt_25_iv_20d=Decimal(str(summary_data.get("exErnDlt25Iv20d", 0))),
            ex_ern_dlt_25_iv_30d=Decimal(str(summary_data.get("exErnDlt25Iv30d", 0))),
            ex_ern_dlt_25_iv_60d=Decimal(str(summary_data.get("exErnDlt25Iv60d", 0))),
            ex_ern_dlt_25_iv_90d=Decimal(str(summary_data.get("exErnDlt25Iv90d", 0))),
            ex_ern_dlt_25_iv_6m=Decimal(str(summary_data.get("exErnDlt25Iv6m", 0))),
            ex_ern_dlt_25_iv_1y=Decimal(str(summary_data.get("exErnDlt25Iv1y", 0))),
            dlt_75_iv_10d=Decimal(str(summary_data.get("dlt75Iv10d", 0))),
            dlt_75_iv_20d=Decimal(str(summary_data.get("dlt75Iv20d", 0))),
            dlt_75_iv_30d=Decimal(str(summary_data.get("dlt75Iv30d", 0))),
            dlt_75_iv_60d=Decimal(str(summary_data.get("dlt75Iv60d", 0))),
            dlt_75_iv_90d=Decimal(str(summary_data.get("dlt75Iv90d", 0))),
            dlt_75_iv_6m=Decimal(str(summary_data.get("dlt75Iv6m", 0))),
            dlt_75_iv_1y=Decimal(str(summary_data.get("dlt75Iv1y", 0))),
            ex_ern_dlt_75_iv_10d=Decimal(str(summary_data.get("exErnDlt75Iv10d", 0))),
            ex_ern_dlt_75_iv_20d=Decimal(str(summary_data.get("exErnDlt75Iv20d", 0))),
            ex_ern_dlt_75_iv_30d=Decimal(str(summary_data.get("exErnDlt75Iv30d", 0))),
            ex_ern_dlt_75_iv_60d=Decimal(str(summary_data.get("exErnDlt75Iv60d", 0))),
            ex_ern_dlt_75_iv_90d=Decimal(str(summary_data.get("exErnDlt75Iv90d", 0))),
            ex_ern_dlt_75_iv_6m=Decimal(str(summary_data.get("exErnDlt75Iv6m", 0))),
            ex_ern_dlt_75_iv_1y=Decimal(str(summary_data.get("exErnDlt75Iv1y", 0))),
            dlt_95_iv_10d=Decimal(str(summary_data.get("dlt95Iv10d", 0))),
            dlt_95_iv_20d=Decimal(str(summary_data.get("dlt95Iv20d", 0))),
            dlt_95_iv_30d=Decimal(str(summary_data.get("dlt95Iv30d", 0))),
            dlt_95_iv_60d=Decimal(str(summary_data.get("dlt95Iv60d", 0))),
            dlt_95_iv_90d=Decimal(str(summary_data.get("dlt95Iv90d", 0))),
            dlt_95_iv_6m=Decimal(str(summary_data.get("dlt95Iv6m", 0))),
            dlt_95_iv_1y=Decimal(str(summary_data.get("dlt95Iv1y", 0))),
            ex_ern_dlt_95_iv_10d=Decimal(str(summary_data.get("exErnDlt95Iv10d", 0))),
            ex_ern_dlt_95_iv_20d=Decimal(str(summary_data.get("exErnDlt95Iv20d", 0))),
            ex_ern_dlt_95_iv_30d=Decimal(str(summary_data.get("exErnDlt95Iv30d", 0))),
            ex_ern_dlt_95_iv_60d=Decimal(str(summary_data.get("exErnDlt95Iv60d", 0))),
            ex_ern_dlt_95_iv_90d=Decimal(str(summary_data.get("exErnDlt95Iv90d", 0))),
            ex_ern_dlt_95_iv_6m=Decimal(str(summary_data.get("exErnDlt95Iv6m", 0))),
            ex_ern_dlt_95_iv_1y=Decimal(str(summary_data.get("exErnDlt95Iv1y", 0))),
            fwd_30_20=Decimal(str(summary_data.get("fwd30_20", 0))),
            fwd_60_30=Decimal(str(summary_data.get("fwd60_30", 0))),
            fwd_90_60=Decimal(str(summary_data.get("fwd90_60", 0))),
            fwd_180_90=Decimal(str(summary_data.get("fwd180_90", 0))),
            fwd_90_30=Decimal(str(summary_data.get("fwd90_30", 0))),
            fex_ern_30_20=Decimal(str(summary_data.get("fexErn30_20", 0))),
            fex_ern_60_30=Decimal(str(summary_data.get("fexErn60_30", 0))),
            fex_ern_90_60=Decimal(str(summary_data.get("fexErn90_60", 0))),
            fex_ern_180_90=Decimal(str(summary_data.get("fexErn180_90", 0))),
            fex_ern_90_30=Decimal(str(summary_data.get("fexErn90_30", 0))),
            ffwd_30_20=Decimal(str(summary_data.get("ffwd30_20", 0))),
            ffwd_60_30=Decimal(str(summary_data.get("ffwd60_30", 0))),
            ffwd_90_60=Decimal(str(summary_data.get("ffwd90_60", 0))),
            ffwd_180_90=Decimal(str(summary_data.get("ffwd180_90", 0))),
            ffwd_90_30=Decimal(str(summary_data.get("ffwd90_30", 0))),
            ffex_ern_30_20=Decimal(str(summary_data.get("ffexErn30_20", 0))),
            ffex_ern_60_30=Decimal(str(summary_data.get("ffexErn60_30", 0))),
            ffex_ern_90_60=Decimal(str(summary_data.get("ffexErn90_60", 0))),
            ffex_ern_180_90=Decimal(str(summary_data.get("ffexErn180_90", 0))),
            ffex_ern_90_30=Decimal(str(summary_data.get("ffexErn90_30", 0))),
            fbfwd_30_20=Decimal(str(summary_data.get("fbfwd30_20", 0))),
            fbfwd_60_30=Decimal(str(summary_data.get("fbfwd60_30", 0))),
            fbfwd_90_60=Decimal(str(summary_data.get("fbfwd90_60", 0))),
            fbfwd_180_90=Decimal(str(summary_data.get("fbfwd180_90", 0))),
            fbfwd_90_30=Decimal(str(summary_data.get("fbfwd90_30", 0))),
            fbfex_ern_30_20=Decimal(str(summary_data.get("fbfexErn30_20", 0))),
            fbfex_ern_60_30=Decimal(str(summary_data.get("fbfexErn60_30", 0))),
            fbfex_ern_90_60=Decimal(str(summary_data.get("fbfexErn90_60", 0))),
            fbfex_ern_180_90=Decimal(str(summary_data.get("fbfexErn180_90", 0))),
            fbfex_ern_90_30=Decimal(str(summary_data.get("fbfexErn90_30", 0))),
            implied_earnings_move=Decimal(str(summary_data.get("impliedEarningsMove", 0))),
            updated_at=self._parse_datetime(summary_data.get("updatedAt"))
        )

    def parse_strike_row(self, strike_data: Dict[str, Any]) -> OratsStrikeRow:
        """
        Parse raw strike data into OratsStrikeRow dataclass
        """
        strike_data = {k: (v if v is not None else 0) for k, v in (strike_data or {}).items()}
        return OratsStrikeRow(
            ticker=strike_data.get("ticker", ""),
            trade_date=self._parse_date(strike_data.get("tradeDate")),
            expir_date=self._parse_date(strike_data.get("expirDate")),
            dte=strike_data.get("dte", 0),
            strike=Decimal(str(strike_data.get("strike", 0))),
            stock_price=Decimal(str(strike_data.get("stockPrice", 0))),
            call_volume=strike_data.get("callVolume", 0),
            call_open_interest=strike_data.get("callOpenInterest", 0),
            call_bid_size=strike_data.get("callBidSize", 0),
            call_ask_size=strike_data.get("callAskSize", 0),
            put_volume=strike_data.get("putVolume", 0),
            put_open_interest=strike_data.get("putOpenInterest", 0),
            put_bid_size=strike_data.get("putBidSize", 0),
            put_ask_size=strike_data.get("putAskSize", 0),
            call_bid_price=Decimal(str(strike_data.get("callBidPrice", 0))),
            call_value=Decimal(str(strike_data.get("callValue", 0))),
            call_ask_price=Decimal(str(strike_data.get("callAskPrice", 0))),
            put_bid_price=Decimal(str(strike_data.get("putBidPrice", 0))),
            put_value=Decimal(str(strike_data.get("putValue", 0))),
            put_ask_price=Decimal(str(strike_data.get("putAskPrice", 0))),
            call_bid_iv=Decimal(str(strike_data.get("callBidIv", 0))),
            call_mid_iv=Decimal(str(strike_data.get("callMidIv", 0))),
            call_ask_iv=Decimal(str(strike_data.get("callAskIv", 0))),
            smv_vol=Decimal(str(strike_data.get("smvVol", 0))),
            put_bid_iv=Decimal(str(strike_data.get("putBidIv", 0))),
            put_mid_iv=Decimal(str(strike_data.get("putMidIv", 0))),
            put_ask_iv=Decimal(str(strike_data.get("putAskIv", 0))),
            residual_rate=Decimal(str(strike_data.get("residualRate", 0))),
            delta=Decimal(str(strike_data.get("delta", 0))),
            gamma=Decimal(str(strike_data.get("gamma", 0))),
            theta=Decimal(str(strike_data.get("theta", 0))),
            vega=Decimal(str(strike_data.get("vega", 0))),
            rho=Decimal(str(strike_data.get("rho", 0))),
            phi=Decimal(str(strike_data.get("phi", 0))),
            driftless_theta=Decimal(str(strike_data.get("driftlessTheta", 0))),
            ext_smv_vol=Decimal(str(strike_data.get("extSmvVol", 0))) if strike_data.get("extSmvVol") else None,
            ext_call_value=Decimal(str(strike_data.get("extCallValue", 0))) if strike_data.get("extCallValue") else None,
            ext_put_value=Decimal(str(strike_data.get("extPutValue", 0))) if strike_data.get("extPutValue") else None,
            spot_price=Decimal(str(strike_data.get("spotPrice", 0))),
            updated_at=self._parse_datetime(strike_data.get("updatedAt"))
        )

    def _parse_date(self, date_str: Optional[str]) -> Optional[date]:
        """Parse date string to date object"""
        if not date_str:
            return None
        from datetime import datetime
        return datetime.strptime(date_str.split('T')[0], '%Y-%m-%d').date()

    def _parse_datetime(self, datetime_str: Optional[str]) -> Optional[datetime]:
        """Parse datetime string to datetime object"""
        if not datetime_str:
            return None
        from datetime import datetime
        # Handle different datetime formats
        for fmt in ['%Y-%m-%dT%H:%M:%S.%f', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S']:
            try:
                return datetime.strptime(datetime_str, fmt)
            except ValueError:
                continue
        # If all formats fail, try to parse just the date part
        return datetime.strptime(datetime_str.split('T')[0], '%Y-%m-%d')
