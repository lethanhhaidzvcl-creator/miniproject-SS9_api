from datetime import datetime, timezone
from typing import Any, List, Optional, Tuple
from fastapi import FastAPI, Request, status, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Task Management System API")

tasks_db = [
    {
        "id": 1, 
        "title": "Thiet ke database Shop AI", 
        "description": "Xay dung bang va toi uu index", 
        "assignee": "QuyDev", 
        "priority": 1, 
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2, 
        "title": "Code bo API Authen", 
        "description": "Trien khai filter verify JWT token", 
        "assignee": "FixerQ", 
        "priority": 2, 
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]

class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=1)  # Bắt buộc, không cho phép chuỗi rỗng
    assignee: str = Field(..., min_length=1)      # Bắt buộc nhập

    @property
    def clean_assignee(self) -> str:
        return " ".join(self.assignee.split())

    priority: int = Field(..., ge=1, le=5)

class TaskStatusUpdateSchema(BaseModel):
    status: str = Field(..., description="Trạng thái mới cần cập nhật (ví dụ: todo, in_progress, done)")

def create_unified_response(
    status_code: int, 
    message: str, 
    data: Any = None, 
    error: Optional[str] = None, 
    path: str = ""
) -> JSONResponse:
    """Đóng gói dữ liệu đầu ra chuẩn đúng 6 trường bắt buộc theo yêu cầu."""
    response_body = {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "path": path
    }
    return JSONResponse(status_code=status_code, content=response_body)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return create_unified_response(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
        data=None,
        error="ERR-VAL-422: Validation error at Request Body fields constraint layout.",
        path=request.url.path
    )

@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    error_detail = str(exc.detail)
    return create_unified_response(
        status_code=exc.status_code,
        message=f"Lỗi: {error_detail.split('||')[0]}",
        data=None,
        error=error_detail.split('||')[-1],
        path=request.url.path
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return create_unified_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Hệ thống gặp sự cố bất ngờ. Vui lòng liên hệ bộ phận kỹ thuật!",
        data=None,
        error="ERR-SYS-500: Internal Server Error. Unhandled exception occurred.",
        path=request.url.path
    )

def calculate_team_metrics() -> Tuple[int, int, float]:
    """
    Xử lý tính toán thuần túy.
    Return về một Tuple chứa đúng 3 giá trị: (tổng_số_công_việc, số_lượng_việc_đã_hoàn_thành, tỷ_lệ_hoàn_thành_phần_trăm)
    """
    total_tasks = len(tasks_db)
    if total_tasks == 0:
        return 0, 0, 0.0
        
    completed_tasks = sum(1 for task in tasks_db if task["status"] == "done")
    completion_rate_percentage = round((completed_tasks / total_tasks) * 100, 2)
    
    return total_tasks, completed_tasks, completion_rate_percentage

@app.get("/tasks", tags=["Tasks"])
async def get_all_tasks(request: Request, status: Optional[str] = None):
    filtered_tasks = tasks_db
    if status:
        filtered_tasks = [task for task in tasks_db if task["status"] == status.lower()]
        
    return create_unified_response(
        status_code=status.HTTP_200_OK,
        message="Lấy danh sách công việc thành công!",
        data=filtered_tasks,
        path=request.url.path
    )

@app.post("/tasks", tags=["Tasks"])
async def create_task(request: Request, task_in: TaskCreateSchema):
    for task in tasks_db:
        if task["title"].strip().lower() == task_in.title.strip().lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tiêu đề công việc này đã tồn tại trong nhóm!||ERR-TASK-01: Task conflict: Title field duplicates an existing record."
            )
            
    max_id = max([task["id"] for task in tasks_db]) if tasks_db else 0
    new_task = {
        "id": max_id + 1,
        "title": task_in.title,
        "description": task_in.description,
        "assignee": task_in.clean_assignee,
        "priority": task_in.priority,
        "status": "todo",
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    }
    
    tasks_db.append(new_task)
    
    return create_unified_response(
        status_code=status.HTTP_201_CREATED,
        message="Khởi tạo công việc mới thành công!",
        data=new_task,
        path=request.url.path
    )

@app.put("/tasks/{task_id}", tags=["Tasks"])
async def update_task_status(request: Request, task_id: int, status_in: TaskStatusUpdateSchema):
    target_task = None
    for task in tasks_db:
        if task["id"] == task_id:
            target_task = task
            break
            
    if not target_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy mã công việc yêu cầu!||ERR-TASK-03: Task ID not found in system database."
        )
        
    if target_task["status"] == "done":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể thay đổi trạng thái của công việc đã hoàn thành!||ERR-TASK-04: Cannot rollback status of an already completed task."
        )
    target_task["status"] = status_in.status
    
    return create_unified_response(
        status_code=status.HTTP_200_OK,
        message="Cập nhật tiến độ công việc thành công!",
        data=target_task,
        path=request.url.path
    )

@app.get("/tasks/analytics/dashboard", tags=["Analytics"])
async def get_dashboard_analytics(request: Request):
    total, completed, rate = calculate_team_metrics()
    
    dashboard_data = {
        "total_tasks": total,
        "completed_tasks": completed,
        "completion_rate_percentage": rate
    }
    
    return create_unified_response(
        status_code=status.HTTP_200_OK,
        message="Lấy số liệu thống kê hiệu suất nhóm thành công!",
        data=dashboard_data,
        path=request.url.path
    )