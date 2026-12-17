from __future__ import annotations

from .models import ProjectProfileId, SampleMessage

SAMPLE_MESSAGES: list[SampleMessage] = [
    SampleMessage(
        id="cake-shop",
        title="Cake Shop Website (Proposal Example)",
        tag="Website · Mixed Gaps",
        profile=ProjectProfileId.WEB_APP,
        message=(
            "Hi, I need a modern 5-page website for my cake shop with online ordering. "
            "I will send my logo. Want it done quickly."
        ),
        sample_reply=(
            "Target launch date is 28 January. Customers should pay via UPI and card, "
            "and I will manage orders. I will send all text, cake photos, and hosting details. "
            "Budget is ₹32,000 with 2 rounds of revisions."
        ),
    ),
    SampleMessage(
        id="conflict-thread",
        title="WhatsApp Scope Creep Thread (Conflicts!)",
        tag="Thread · 3 Messages",
        profile=ProjectProfileId.WEB_APP,
        is_thread=True,
        message=(
            "[10:12 AM] Client: Hi! Keep it a simple 1-page site for our bakery, budget ₹15,000. Need it by 25 January.\n"
            "[10:19 AM] Client: Oh also add a blog, user login, and online checkout please.\n"
            "[10:27 AM] Client: Actually let's make it 5 pages and launch before 10 January. We can stretch budget to ₹28,000."
        ),
        sample_reply=(
            "Good catch — let's lock in a 5-page site with blog and online checkout (UPI and card), "
            "final deadline 25 January, budget ₹28,000, and I will provide all text, photos, and hosting. "
            "2 rounds of revisions works."
        ),
    ),
    SampleMessage(
        id="hinglish-whatsapp",
        title="Hinglish WhatsApp Chat",
        tag="Hinglish · Informal",
        profile=ProjectProfileId.WEB_APP,
        message=(
            "Bhai ek simple sa portfolio website chahiye for my photography studio, "
            "3 pages enough hai with contact form and WhatsApp button. "
            "Budget sasta rakhna, aur thoda jaldi chahiye, baaki details baad mein dekh lenge."
        ),
        sample_reply=(
            "Deadline 18 February rakh lo, budget ₹18,000 final hai. "
            "I will send all studio photos, text, and domain hosting. 2 rounds of revisions."
        ),
    ),
    SampleMessage(
        id="promo-video",
        title="Instagram Reels Video Brief",
        tag="Video Profile",
        profile=ProjectProfileId.VIDEO,
        message=(
            "Hey! Looking for 4 promo reels for our coffee brand with catchy edits and trendy transitions. "
            "Need them by 20 January. Budget is ₹22,000."
        ),
        sample_reply=(
            "Each reel should be 30-second in 9:16 vertical 1080p with captions. "
            "We will share raw footage and script. 2 rounds of revisions included."
        ),
    ),
    SampleMessage(
        id="copywriting-saas",
        title="SaaS Copywriting Request",
        tag="Copywriting Profile",
        profile=ProjectProfileId.COPYWRITING,
        message=(
            "Hi, we need 5 blog posts for our B2B fintech startup by 30 January. "
            "Make them viral and engaging. Budget is ₹25,000."
        ),
        sample_reply=(
            "Each post should be 1,000 words in a conversational tone for B2B founders. "
            "We will share SEO keywords and outline in Google Docs, 2 revisions included."
        ),
    ),
    SampleMessage(
        id="detailed-ready",
        title="Clear Detailed Brief (High Readiness)",
        tag="Ready for Kickoff",
        profile=ProjectProfileId.AUTO,
        message=(
            "We need a 4-page landing website for our dental clinic built on Webflow "
            "with a contact form and appointment booking calendar. "
            "Deadline is in 2 weeks (by 15 February). "
            "We will provide all text, clinic photos, logo, and domain hosting. "
            "Budget is ₹40,000. Includes 2 rounds of revisions and final approval by Dr. Mehta."
        ),
    ),
    SampleMessage(
        id="ultra-short",
        title="Ultra-Short Request (Edge Case)",
        tag="Edge Case · 3 Words",
        profile=ProjectProfileId.AUTO,
        message="Need a website.",
        sample_reply=(
            "It is a 4-page portfolio site for my architecture firm with a contact form. "
            "Need it by 10 February. Budget is ₹25,000. I will share text and photos."
        ),
    ),
]
