"""GICS sub-industry -> industry group mapping (GICS structure effective March 2023).

Wikipedia's S&P 500 list gives sector and sub-industry only, so industry groups are
derived here. tests/test_gics.py checks that every sub-industry in the current
constituents snapshot maps to one of the 25 groups locked in config/spec.yaml.
"""
from __future__ import annotations

import pandas as pd

_GROUPS: dict[str, list[str]] = {
    "Energy": [
        "Integrated Oil & Gas", "Oil & Gas Drilling", "Oil & Gas Equipment & Services",
        "Oil & Gas Exploration & Production", "Oil & Gas Refining & Marketing",
        "Oil & Gas Storage & Transportation", "Coal & Consumable Fuels",
    ],
    "Materials": [
        "Commodity Chemicals", "Diversified Chemicals", "Fertilizers & Agricultural Chemicals",
        "Industrial Gases", "Specialty Chemicals", "Construction Materials",
        "Metal, Glass & Plastic Containers", "Paper & Plastic Packaging Products & Materials",
        "Aluminum", "Diversified Metals & Mining", "Copper", "Gold", "Precious Metals & Minerals",
        "Silver", "Steel", "Forest Products", "Paper Products",
    ],
    "Capital Goods": [
        "Aerospace & Defense", "Building Products", "Construction & Engineering",
        "Electrical Components & Equipment", "Heavy Electrical Equipment",
        "Industrial Conglomerates", "Construction Machinery & Heavy Transportation Equipment",
        "Agricultural & Farm Machinery", "Industrial Machinery & Supplies & Components",
        "Trading Companies & Distributors",
    ],
    "Commercial & Professional Services": [
        "Commercial Printing", "Environmental & Facilities Services", "Office Services & Supplies",
        "Diversified Support Services", "Security & Alarm Services",
        "Data Processing & Outsourced Services", "Human Resource & Employment Services",
        "Research & Consulting Services",
    ],
    "Transportation": [
        "Air Freight & Logistics", "Passenger Airlines", "Marine Transportation",
        "Rail Transportation", "Cargo Ground Transportation", "Passenger Ground Transportation",
        "Airport Services", "Highways & Railtracks", "Marine Ports & Services",
    ],
    "Automobiles & Components": [
        "Automotive Parts & Equipment", "Tires & Rubber", "Automobile Manufacturers",
        "Motorcycle Manufacturers",
    ],
    "Consumer Durables & Apparel": [
        "Consumer Electronics", "Home Furnishings", "Homebuilding", "Household Appliances",
        "Housewares & Specialties", "Leisure Products", "Apparel, Accessories & Luxury Goods",
        "Footwear", "Textiles",
    ],
    "Consumer Services": [
        "Casinos & Gaming", "Hotels, Resorts & Cruise Lines", "Leisure Facilities", "Restaurants",
        "Education Services", "Specialized Consumer Services",
    ],
    "Consumer Discretionary Distribution & Retail": [
        "Distributors", "Broadline Retail", "Apparel Retail", "Computer & Electronics Retail",
        "Home Improvement Retail", "Other Specialty Retail", "Automotive Retail",
        "Homefurnishing Retail",
    ],
    "Consumer Staples Distribution & Retail": [
        "Drug Retail", "Food Distributors", "Food Retail", "Consumer Staples Merchandise Retail",
    ],
    "Food, Beverage & Tobacco": [
        "Brewers", "Distillers & Vintners", "Soft Drinks & Non-alcoholic Beverages",
        "Agricultural Products & Services", "Packaged Foods & Meats", "Tobacco",
    ],
    "Household & Personal Products": ["Household Products", "Personal Care Products"],
    "Health Care Equipment & Services": [
        "Health Care Equipment", "Health Care Supplies", "Health Care Distributors",
        "Health Care Services", "Health Care Facilities", "Managed Health Care",
        "Health Care Technology",
    ],
    "Pharmaceuticals, Biotechnology & Life Sciences": [
        "Biotechnology", "Pharmaceuticals", "Life Sciences Tools & Services",
    ],
    "Banks": ["Diversified Banks", "Regional Banks"],
    "Financial Services": [
        "Diversified Financial Services", "Multi-Sector Holdings", "Specialized Finance",
        "Commercial & Residential Mortgage Finance", "Transaction & Payment Processing Services",
        "Consumer Finance", "Asset Management & Custody Banks", "Investment Banking & Brokerage",
        "Diversified Capital Markets", "Financial Exchanges & Data", "Mortgage REITs",
    ],
    "Insurance": [
        "Insurance Brokers", "Life & Health Insurance", "Multi-line Insurance",
        "Property & Casualty Insurance", "Reinsurance",
    ],
    "Software & Services": [
        "IT Consulting & Other Services", "Internet Services & Infrastructure",
        "Application Software", "Systems Software",
    ],
    "Technology Hardware & Equipment": [
        "Communications Equipment", "Technology Hardware, Storage & Peripherals",
        "Electronic Equipment & Instruments", "Electronic Components",
        "Electronic Manufacturing Services", "Technology Distributors",
    ],
    "Semiconductors & Semiconductor Equipment": [
        "Semiconductor Materials & Equipment", "Semiconductors",
    ],
    "Telecommunication Services": [
        "Alternative Carriers", "Integrated Telecommunication Services",
        "Wireless Telecommunication Services",
    ],
    "Media & Entertainment": [
        "Advertising", "Broadcasting", "Cable & Satellite", "Publishing",
        "Movies & Entertainment", "Interactive Home Entertainment", "Interactive Media & Services",
    ],
    "Utilities": [
        "Electric Utilities", "Gas Utilities", "Multi-Utilities", "Water Utilities",
        "Independent Power Producers & Energy Traders", "Renewable Electricity",
    ],
    "Equity Real Estate Investment Trusts (REITs)": [
        "Diversified REITs", "Industrial REITs", "Hotel & Resort REITs", "Office REITs",
        "Health Care REITs", "Multi-Family Residential REITs", "Single-Family Residential REITs",
        "Retail REITs", "Other Specialized REITs", "Self-Storage REITs", "Telecom Tower REITs",
        "Timber REITs", "Data Center REITs",
    ],
    "Real Estate Management & Development": [
        "Diversified Real Estate Activities", "Real Estate Operating Companies",
        "Real Estate Development", "Real Estate Services",
    ],
}

SUB_TO_GROUP: dict[str, str] = {s: g for g, subs in _GROUPS.items() for s in subs}
INDUSTRY_GROUPS: list[str] = list(_GROUPS)


def add_industry_group(df: pd.DataFrame) -> pd.DataFrame:
    """Add an `industry_group` column; raises if any sub-industry is unmapped."""
    out = df.copy()
    out["industry_group"] = out["sub_industry"].map(SUB_TO_GROUP)
    unmapped = sorted(out.loc[out["industry_group"].isna(), "sub_industry"].unique())
    if unmapped:
        raise KeyError(f"unmapped GICS sub-industries: {unmapped}")
    return out
