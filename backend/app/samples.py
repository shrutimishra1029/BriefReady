from __future__ import annotations

from .models import SampleMessage

SAMPLE_MESSAGES: list[SampleMessage] = [
    SampleMessage(
        id="cake-shop",
        title="Cake Shop Website (Proposal Example)",
        tag="Website · Mixed Gaps",
        message=(
            "Hi, I need a modern 5-page website for my cake shop with online ordering. "
            "I will send my logo. Want it done quickly."
        ),
    ),
    SampleMessage(
        id="hinglish-whatsapp",
        title="Hinglish WhatsApp Chat",
        tag="Hinglish · Informal",
        message=(
            "Bhai ek simple sa portfolio website chahiye for my photography studio, "
            "3 pages enough hai with contact form and WhatsApp button. "
            "Budget sasta rakhna, aur thoda jaldi chahiye, baaki details baad mein dekh lenge."
        ),
    ),
    SampleMessage(
        id="ultra-short",
        title="Ultra-Short Request (Edge Case)",
        tag="Edge Case · 3 Words",
        message="Need a website.",
    ),
    SampleMessage(
        id="promo-video",
        title="30-Second Promo Video",
        tag="Video · Non-Web",
        message=(
            "Hey! Looking for a 30-second promo video for our coffee brand in 1080p vertical "
            "with captions and background music. Need it by 20 January. "
            "We will share raw footage and script. Budget is ₹18,000. "
            "Looking for something trendy and catchy."
        ),
    ),
    SampleMessage(
        id="detailed-ready",
        title="Clear Detailed Brief (High Readiness)",
        tag="Ready for Kickoff",
        message=(
            "We need a 4-page landing website for our dental clinic built on Webflow "
            "with a contact form and appointment booking calendar. "
            "Deadline is in 2 weeks (by 15 February). "
            "We will provide all text, clinic photos, logo, and domain hosting. "
            "Budget is ₹40,000. Includes 2 rounds of revisions and final approval by Dr. Mehta."
        ),
    ),
    SampleMessage(
        id="logo-vague",
        title="Vague Branding Package",
        tag="Design · Heavy Gaps",
        message=(
            "Hi, I want a full package for my new clothing brand — something digital and premium "
            "that looks aesthetic and minimal. Affordable price please, need it ASAP!"
        ),
    ),
]
