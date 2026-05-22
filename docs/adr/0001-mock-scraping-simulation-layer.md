# Mock Scraping Simulation Layer

Due to the dynamic nature, instability, and aggressive anti-scraping protections (e.g., Cloudflare) of live tennis statistical websites, we decided to mock the mid-tournament scraping engine with a simulation layer and static fallback data. This ensures high system reliability, stable offline testing, and predictable performance, at the cost of real-time data updates when live sites are protected or unreachable.
