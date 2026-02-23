"""
Rate limiting middleware using in-memory token bucket algorithm.
Prevents API abuse and ensures fair resource usage.
"""

import time
import logging
from typing import Dict, Tuple
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from fastapi import Request

from app.config import RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS

logger = logging.getLogger(__name__)


class TokenBucket:
    """
    Token bucket rate limiter.
    
    Algorithm:
    - Each IP gets a bucket with capacity = RATE_LIMIT_REQUESTS tokens
    - Tokens refill at rate of 1 token per (WINDOW / RATE_LIMIT) seconds
    - Request consumes 1 token
    - If no tokens available, request is rejected
    
    Why token bucket over sliding window:
    - Allows burst traffic up to capacity
    - Simpler and more efficient than sliding window
    - More forgiving for legitimate traffic spikes
    """
    
    def __init__(self, capacity: int = RATE_LIMIT_REQUESTS, refill_rate: float = 1.0):
        """
        Initialize token bucket.
        
        Args:
            capacity: Max tokens in bucket
            refill_rate: Tokens to add per second
        """
        self.capacity = capacity
        self.tokens = capacity  # Start with full bucket
        self.refill_rate = refill_rate
        self.last_refill = time.time()
    
    def consume(self, tokens: int = 1) -> bool:
        """
        Attempt to consume tokens.
        
        Args:
            tokens: Number of tokens to consume
            
        Returns:
            True if tokens available, False otherwise
        """
        # Refill tokens based on time elapsed
        now = time.time()
        time_passed = now - self.last_refill
        tokens_to_add = time_passed * self.refill_rate
        
        self.tokens = min(self.capacity, self.tokens + tokens_to_add)
        self.last_refill = now
        
        # Try to consume
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        
        return False


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware that tracks requests by client IP.
    """
    
    def __init__(self, app, requests_per_window: int = RATE_LIMIT_REQUESTS, 
                 window_seconds: int = RATE_LIMIT_WINDOW_SECONDS):
        """
        Initialize rate limit middleware.
        
        Args:
            app: FastAPI app instance
            requests_per_window: Max requests per time window
            window_seconds: Time window in seconds
        """
        super().__init__(app)
        self.requests_per_window = requests_per_window
        self.window_seconds = window_seconds
        
        # Calculate refill rate: tokens per second
        # E.g., 10 requests per 60 seconds = 10/60 = 0.167 tokens/sec
        self.refill_rate = requests_per_window / window_seconds
        
        # Store token buckets per IP
        self.buckets: Dict[str, TokenBucket] = defaultdict(
            lambda: TokenBucket(capacity=requests_per_window, refill_rate=self.refill_rate)
        )
        
        logger.info(f"Rate limiter initialized: {requests_per_window} req/{window_seconds}s")
    
    async def dispatch(self, request: Request, call_next):
        """
        Intercept request and apply rate limiting.
        """
        # Extract client IP
        # X-Forwarded-For is set by reverse proxies
        client_ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown")
        if "," in client_ip:
            # Multiple IPs in X-Forwarded-For, take first
            client_ip = client_ip.split(",")[0].strip()
        
        # Get or create bucket for this IP
        bucket = self.buckets[client_ip]
        
        # Check rate limit
        if not bucket.consume():
            logger.warning(f"Rate limit exceeded for IP: {client_ip}")
            
            return JSONResponse(
                status_code=429,
                content={
                    "error": "RateLimitExceeded",
                    "detail": f"Rate limit exceeded: {self.requests_per_window} requests per {self.window_seconds} seconds",
                    "retry_after": int(self.window_seconds)
                },
                headers={"Retry-After": str(int(self.window_seconds))}
            )
        
        # Request allowed, proceed
        response = await call_next(request)
        
        # Add rate limit info headers
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_window)
        response.headers["X-RateLimit-Window"] = str(self.window_seconds)
        
        return response
    
    def get_stats(self) -> Dict:
        """Get rate limiter statistics."""
        return {
            "tracked_ips": len(self.buckets),
            "requests_per_window": self.requests_per_window,
            "window_seconds": self.window_seconds,
            "refill_rate": self.refill_rate
        }


# Cleanup old buckets periodically (prevents memory leak)
def cleanup_rate_limit_buckets(middleware: RateLimitMiddleware, max_age_seconds: int = 3600):
    """
    Remove old bucket entries to prevent unbounded memory growth.
    Should be called periodically (e.g., in a background task).
    
    Args:
        middleware: RateLimitMiddleware instance
        max_age_seconds: Remove buckets not accessed in this time
    """
    current_time = time.time()
    to_remove = []
    
    for ip, bucket in middleware.buckets.items():
        age = current_time - bucket.last_refill
        if age > max_age_seconds:
            to_remove.append(ip)
    
    for ip in to_remove:
        del middleware.buckets[ip]
    
    if to_remove:
        logger.info(f"Cleaned up {len(to_remove)} old rate limit buckets")
