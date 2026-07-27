"""Skylark brand styling for the Streamlit application."""

from __future__ import annotations

import streamlit as st


def inject_css() -> None:
    """Inject custom CSS for the Skylark brand. Call once at top of app.py.

    Includes Inter font, header gradient, chat message styling, a
    data-quality badge class, responsive layout, and hidden Streamlit branding.
    """
    st.markdown(
        """
        <link rel="preconnect" href="https://fonts.googleapis.com">
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
        <style>
          html, body, [class*="css"] {
            font-family: 'Inter', sans-serif;
          }
          h1 {
            background: linear-gradient(90deg, #0f766e 0%, #2563eb 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            font-weight: 700;
          }
          .main .block-container {
            width: 60%;
            max-width: 960px;
            padding-top: 2rem;
          }
          @media (max-width: 768px) {
            .main .block-container {
              width: 100%;
              max-width: 100%;
            }
          }
          [data-testid="stChatMessage"] {
            border-radius: 12px;
            padding: 0.25rem 0.5rem;
          }
          [data-testid="stChatMessage"][data-testid*="user"] {
            background-color: #f0fdfa;
          }
          [data-testid="stChatMessage"][data-testid*="assistant"] {
            background-color: #f8fafc;
          }
          .data-quality-badge {
            display: inline-block;
            background: #fef3c7;
            color: #92400e;
            border-radius: 999px;
            padding: 0.15rem 0.65rem;
            font-size: 0.8rem;
            font-weight: 600;
          }
          footer, #MainMenu {
            visibility: hidden;
          }
          header[data-testid="stHeader"] {
            background: transparent;
          }
        </style>
        """,
        unsafe_allow_html=True,
    )
