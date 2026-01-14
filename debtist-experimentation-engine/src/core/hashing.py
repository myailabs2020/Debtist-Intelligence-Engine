import mmh3

class Hasher:
    @staticmethod
    def get_hash_score(key: str, salt: str) -> int:
        """
        Returns a deterministic integer between 0 and 9999 (Basis Points).
        Used to determine if a user falls into a 5% bucket.
        """
        # Combine ID and Experiment Salt to ensure different experiments 
        # have different distributions (Orthogonality).
        combined_key = f"{key}-{salt}"
        
        # MurmurHash3 32-bit (unsigned)
        hash_val = mmh3.hash(combined_key, signed=False)
        
        # Modulo 10000 gives us 0-9999 bucket
        return hash_val % 10000