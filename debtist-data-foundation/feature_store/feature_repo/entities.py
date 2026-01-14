from feast import Entity

# Define the primary key for our cases
case = Entity(
    name="case_id", 
    join_keys=["case_id"], 
    description="Unique identifier for a debt case"
)