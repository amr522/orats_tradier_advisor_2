#!/usr/bin/env python3
"""
ORATS-Tradier Advisor - Implementation Verification
This script verifies that the implementation matches the specifications.
"""

import os
from pathlib import Path
from typing import Dict, List
import sys

# Add the backend directory to the path so imports work properly
sys.path.insert(0, "/Users/Heidak/Desktop/orats_tradier_advisor_2/backend")

PROJ_ROOT = Path("/Users/Heidak/Desktop/orats_tradier_advisor_2/backend")


def verify_architecture_principles():
    """Verify core architectural principles"""
    print("=" * 80)
    print("VERIFICATION: Architecture Principles Compliance")
    print("=" * 80)
    
    # Check folder structure exists
    required_dirs = [
        "app/api/v1", 
        "app/core", 
        "app/data", 
        "app/db",
        "app/db/crud",
        "app/domain",
        "app/domain/services",
        "app/utils"
    ]
    
    all_dirs_exist = True
    for req_dir in required_dirs:
        full_path = PROJ_ROOT / req_dir
        exists = full_path.exists()
        print(f"  {req_dir}: {'✓' if exists else '✗'}")
        if not exists:
            all_dirs_exist = False
    
    print(f"\nArchitecture structure: {'PASS' if all_dirs_exist else 'FAIL'}")
    return all_dirs_exist


def verify_domain_only_logic():
    """Verify all trading logic is in domain layer"""
    print("\n" + "=" * 80)
    print("VERIFICATION: Domain-Only Trading Logic")
    print("=" * 80)
    
    # Check domain files exist
    domain_files = [
        "advisor.py",
        "exits.py", 
        "features_orats.py",
        "features_ta.py",
        "llm_payloads.py",
        "llm_mappers.py"
    ]
    
    all_domain_files_exist = True
    for file in domain_files:
        file_path = PROJ_ROOT / "app" / "domain" / file
        exists = file_path.exists()
        print(f"  domain/{file}: {'✓' if exists else '✗'}")
        if not exists:
            all_domain_files_exist = False
    
    # Check for services
    service_files = [
        "service_advisor.py",
        "service_positions.py", 
        "service_sentiment.py",
        "service_macro.py"
    ]
    
    services_dir = PROJ_ROOT / "app" / "domain" / "services"
    all_services_exist = True
    for file in service_files:
        file_path = services_dir / file
        exists = file_path.exists()
        print(f"  domain/services/{file}: {'✓' if exists else '✗'}")
        if not exists:
            all_services_exist = False
    
    # Check API routes are thin
    api_files_with_logic = []
    
    api_dir = PROJ_ROOT / "app" / "api" / "v1" / "endpoints"
    for api_file in api_dir.glob("*.py"):
        with open(api_file, 'r') as f:
            content = f.read()
        
        # Look for trading logic in API files (should be minimal)
        has_complex_logic = any(keyword in content.lower() for keyword in [
            "calculate_conviction", "determine_direction", "select_instrument_type",
            "build_candidate", "advisor_component", "conviction_calculation",
            "exit_evaluation_logic", "sentiment_analysis_logic"
        ])
        
        if has_complex_logic:
            api_files_with_logic.append(api_file.name)
            print(f"  ✗ {api_file.name}: CONTAINS COMPLEX TRADING LOGIC")
        else:
            print(f"  ✓ {api_file.name}: THIN WRAPPER")
    
    domain_logic_ok = all_domain_files_exist and all_services_exist
    api_thin = len(api_files_with_logic) == 0
    
    result = domain_logic_ok and api_thin
    print(f"\nDomain-only logic: {'PASS' if result else 'FAIL'}")
    return result


def verify_orats_tradier_responsibility():
    """Verify ORATS vs Tradier responsibilities"""
    print("\n" + "=" * 80)
    print("VERIFICATION: ORATS vs Tradier Responsibility")
    print("=" * 80)
    
    orats_path = PROJ_ROOT / "app" / "data" / "orats_client.py"
    tradier_path = PROJ_ROOT / "app" / "data" / "tradier_client.py"
    
    orats_exists = orats_path.exists()
    tradier_exists = tradier_path.exists()
    
    print(f"  ORATS client exists: {'✓' if orats_exists else '✗'}")
    print(f"  Tradier client exists: {'✓' if tradier_exists else '✗'}")
    
    orats_has_greeks = False
    orats_has_iv_hv = False
    tradier_has_quotes = False
    tradier_has_greeks = False
    
    if orats_path.exists():
        with open(orats_path, 'r') as f:
            orats_content = f.read()
        orats_has_greeks = any(greek in orats_content.lower() for greek in ["delta", "gamma", "theta", "vega"])
        orats_has_iv_hv = "iv" in orats_content.lower() and "hv" in orats_content.lower()
        print(f"  ORATS has Greeks: {'✓' if orats_has_greeks else '✗'}")
        print(f"  ORATS has IV/HV: {'✓' if orats_has_iv_hv else '✗'}")
    
    if tradier_path.exists():
        with open(tradier_path, 'r') as f:
            tradier_content = f.read()
        tradier_has_quotes = any(quote_term in tradier_content.lower() for quote_term in ["quote", "bid", "ask", "last"])
        tradier_has_greeks = any(greek in tradier_content.lower() for greek in ["delta", "gamma", "theta", "vega"])
        print(f"  Tradier has Quotes: {'✓' if tradier_has_quotes else '✗'}")
        print(f"  Tradier has Greeks (should be minimal): {'✗' if tradier_has_greeks else '✓'}")
    
    # ORATS should have greeks/IV/HV, Tradier should have quotes but minimal greeks
    correct_responsibility = orats_exists and tradier_exists and orats_has_greeks and orats_has_iv_hv and tradier_has_quotes and not tradier_has_greeks
    print(f"\nORATS/Tradier responsibility: {'PASS' if correct_responsibility else 'FAIL'}")
    return correct_responsibility


def verify_database_schema():
    """Verify database schema matches spec"""
    print("\n" + "=" * 80)
    print("VERIFICATION: Database Schema Alignment")
    print("=" * 80)
    
    models_path = PROJ_ROOT / "app" / "db" / "models.py"
    if not models_path.exists():
        print("  Models file does not exist: FAIL")
        return False
    
    with open(models_path, 'r') as f:
        models_content = f.read()
    
    # Required tables/models in the schema
    required_models = [
        "class Symbol(",      # symbols table
        "class Setting(",     # settings table  
        "class MacroSnapshot(",    # macro_snapshots table
        "class SentimentSnapshot(",  # sentiment_snapshots table
        "class Scan(",        # scans table
        "class Recommendation(",   # recommendations table
        "class Position(",    # positions table
        "class Log("          # logs table
    ]
    
    schema_compliance = True
    for model in required_models:
        has_model = model in models_content
        print(f"  {model[:-1]}: {'✓' if has_model else '✗'}")
        if not has_model:
            schema_compliance = False
    
    print(f"\nDatabase schema alignment: {'PASS' if schema_compliance else 'FAIL'}")
    return schema_compliance


def verify_api_endpoints():
    """Verify API endpoints match spec"""
    print("\n" + "=" * 80)
    print("VERIFICATION: API Endpoint Alignment")
    print("=" * 80)
    
    # Check required route files exist
    endpoints_dir = PROJ_ROOT / "app" / "api" / "v1" / "endpoints"
    required_route_files = [
        "advisor.py",
        "positions.py", 
        "settings.py",
        "logs.py",
        "control.py",
        "exports.py",
    ]
    
    all_route_files_exist = True
    for file in required_route_files:
        file_path = endpoints_dir / file
        exists = file_path.exists()
        print(f"  {file}: {'✓' if exists else '✗'}")
        if not exists:
            all_route_files_exist = False

    # Check for required endpoints in files (this is a simplified check)
    all_endpoints_exist = True
    for route_file in endpoints_dir.glob("*.py"):
        with open(route_file, 'r') as f:
            content = f.read()
        
        # Check for critical endpoints in each file
        file_name = route_file.name
        has_critical_endpoints = False
        
        if "advisor" in file_name:
            has_critical_endpoints = "/trades" in content and "advisor" in content
        elif "positions" in file_name:
            has_critical_endpoints = "positions" in content
        elif "settings" in file_name:
            has_critical_endpoints = "settings" in content
        elif "logs" in file_name:
            has_critical_endpoints = "logs" in content
        elif "control" in file_name:
            has_critical_endpoints = "control" in content or "status" in content or "panic" in content
        elif "exports" in file_name:
            has_critical_endpoints = "exports" in content or "excel" in content

        if not has_critical_endpoints:
            print(f"  ✗ {file_name}: MISSING CRITICAL ENDPOINTS")
            all_endpoints_exist = False
        else:
            print(f"  ✓ {file_name}: HAS APPROPRIATE ENDPOINTS")
    
    result = all_route_files_exist and all_endpoints_exist
    print(f"\nAPI endpoint alignment: {'PASS' if result else 'FAIL'}")
    return result


def verify_llm_contracts():
    """Verify LLM contracts match spec"""
    print("\n" + "=" * 80)
    print("VERIFICATION: LLM Contract Alignment") 
    print("=" * 80)
    
    llm_payloads_path = PROJ_ROOT / "app" / "domain" / "llm_payloads.py"
    if not llm_payloads_path.exists():
        print("  LLM payloads file does not exist: FAIL")
        return False
    
    with open(llm_payloads_path, 'r') as f:
        content = f.read()
    
    # Required LLM payload classes
    required_classes = [
        "NewsSentimentRequest",
        "NewsSentimentResponse",
        "ExitDecisionRequest", 
        "ExitDecisionResponse",
        "TradeExplanationRequest",
        "TradeExplanationResponse"
    ]
    
    all_classes_present = True
    for cls_name in required_classes:
        has_class = f"class {cls_name}" in content
        print(f"  {cls_name}: {'✓' if has_class else '✗'}")
        if not has_class:
            all_classes_present = False
    
    print(f"\nLLM contracts alignment: {'PASS' if all_classes_present else 'FAIL'}")
    return all_classes_present


def verify_no_auto_execution():
    """Verify no auto-execution functionality exists"""
    print("\n" + "=" * 80)
    print("VERIFICATION: No Auto-Execution")
    print("=" * 80)
    
    # Search for any order execution functions across entire codebase
    suspicious_terms = [
        'place_order', 'send_order', 'execute_order', 'submit_order', 'order_route',
        'broker_order', 'trade_execute', 'buy_order', 'sell_order', '/orders',
        'market_order', 'limit_order', 'stop_order', 'order_submission',
        'auto_trade', 'auto_execute', 'auto_submit', 'trade_route'
    ]
    
    found_terms = []
    for py_file in PROJ_ROOT.rglob("*.py"):
        with open(py_file, 'r') as f:
            file_content = f.read().lower()
        
        for term in suspicious_terms:
            if term in file_content:
                found_terms.append((str(py_file.relative_to(PROJ_ROOT)), term))
    
    if found_terms:
        print("  ⚠ AUTO-EXECUTION FUNCTIONALITY DETECTED:")
        for file_path, term in found_terms:
            print(f"    - {file_path}: {term}")
        print(f"\nAuto-execution check: FAIL")
        return False
    else:
        print("  ✓ No auto-execution functionality found")
        print(f"\nAuto-execution check: PASS")
        return True


def verify_trading_logic_components():
    """Verify key trading logic components are implemented"""
    print("\n" + "=" * 80)
    print("VERIFICATION: Trading Logic Components")
    print("=" * 80)
    
    # Check for key trading logic components
    components = {
        "Advisor module": PROJ_ROOT / "app" / "domain" / "advisor.py",
        "Exit module": PROJ_ROOT / "app" / "domain" / "exits.py", 
        "ORATS features": PROJ_ROOT / "app" / "domain" / "features_orats.py",
        "TA features": PROJ_ROOT / "app" / "domain" / "features_ta.py",
        "ORATS client": PROJ_ROOT / "app" / "data" / "orats_client.py",
        "Tradier client": PROJ_ROOT / "app" / "data" / "tradier_client.py",
        "Scheduler": PROJ_ROOT / "app" / "core" / "scheduler.py",
        "Market hours": PROJ_ROOT / "app" / "core" / "market_hours.py"
    }
    
    all_components_exist = True
    for component, path in components.items():
        exists = path.exists()
        print(f"  {component}: {'✓' if exists else '✗'}")
        if not exists:
            all_components_exist = False
    
    print(f"\nTrading logic components: {'PASS' if all_components_exist else 'FAIL'}")
    return all_components_exist


def main():
    """Main verification function"""
    print("ORATS-Tradier Advisor Implementation Verification")
    print("=" * 80)
    
    results = {}
    
    print("\n1. Running Architecture Verification...")
    results['architecture'] = verify_architecture_principles()
    
    print("\n2. Running Domain Logic Verification...")
    results['domain_logic'] = verify_domain_only_logic()
    
    print("\n3. Running ORATS/Tradier Responsibility Verification...")
    results['orats_tradier'] = verify_orats_tradier_responsibility()
    
    print("\n4. Running Database Schema Verification...")
    results['db_schema'] = verify_database_schema()
    
    print("\n5. Running API Endpoint Verification...")
    results['api_endpoints'] = verify_api_endpoints()
    
    print("\n6. Running LLM Contract Verification...")
    results['llm_contracts'] = verify_llm_contracts()
    
    print("\n7. Running Trading Logic Components Verification...")
    results['trading_logic'] = verify_trading_logic_components()
    
    print("\n8. Running No Auto-Execution Verification...")
    results['no_auto_execution'] = verify_no_auto_execution()
    
    print("\n" + "=" * 80)
    print("FINAL SUMMARY")
    print("=" * 80)
    
    for check, result in results.items():
        status = "PASS" if result else "FAIL"
        print(f"{check.replace('_', ' ').title():<25}: {status}")
    
    total_passed = sum(results.values())
    total_checks = len(results)
    print(f"\nOverall: {total_passed}/{total_checks} checks passed")
    
    if total_passed == total_checks:
        print("\n✅ IMPLEMENTATION FULLY MATCHES SPECIFICATION")
        return True
    else:
        print(f"\n⚠ {total_checks - total_passed} CHECKS FAILED - REVIEW IMPLEMENTATION")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
