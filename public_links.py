"""Public customer-facing links only. Never store leads or credentials here."""
ENROLL = 'https://www.energyego.co/br/lubbockpowerbroker'
DASH = 'https://shaunkmorgan.github.io/lubbock-electricity-rates/'
# Owner-provided published responder link; never use the private editor URL.
RENEWAL_FORM = 'https://forms.gle/4vvztUZqpomGMFyh7'
RENEWAL = RENEWAL_FORM or DASH + '#renewal'
PHONE = '806-319-5429'

# Owner-approved registered broker identification for public advertising.
BROKER_FOOTER = 'Shaun Morgan | Lubbock Power Broker | Texas electricity broker BR250117'

def without_broker_footer(caption):
    """Normalize legacy and new captions for duplicate detection."""
    caption = caption.rstrip()
    if caption.endswith(BROKER_FOOTER):
        return caption[:-len(BROKER_FOOTER)].rstrip()
    return caption

def with_broker_footer(caption):
    return without_broker_footer(caption) + "\n\n" + BROKER_FOOTER
