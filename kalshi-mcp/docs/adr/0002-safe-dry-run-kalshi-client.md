# Safe Dry-Run Kalshi Client by Default

To prevent accidental financial loss during development, testing, and debugging, the prediction market client wrapper (Kalshi API) is designed to operate in a safe "dry-run" simulation mode by default. Orders are logged and simulated rather than submitted to the live production exchange, unless explicitly configured with active API credentials and set to live execution mode in configuration variables.
